package br.com.eyemouse

import android.app.*
import android.content.*
import android.content.pm.ServiceInfo
import android.graphics.Bitmap
import android.graphics.Matrix
import android.os.*
import android.util.Size
import android.widget.Toast
import androidx.camera.core.*
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.core.content.ContextCompat
import androidx.lifecycle.LifecycleService
import com.google.mediapipe.framework.image.BitmapImageBuilder
import com.google.mediapipe.framework.image.MPImage
import com.google.mediapipe.tasks.core.BaseOptions
import com.google.mediapipe.tasks.vision.core.RunningMode
import com.google.mediapipe.tasks.vision.facelandmarker.FaceLandmarker
import java.util.concurrent.Executors

class TrackingService:LifecycleService(){
    private val worker=Executors.newSingleThreadExecutor()
    private val main=Handler(Looper.getMainLooper())
    @Volatile private var closing=false
    private var provider:ProcessCameraProvider?=null
    private var detector:FaceLandmarker?=null // worker thread only
    private var lastTimestamp=0L
    private var started=false;private var mode=ControlMode.CURSOR
    private var dwellMs=1000L
    private var stability=StabilityProfile.STABLE
    private var lastFrame=0L;private var lastSize:Pair<Int,Int>?=null
    private var session=CalibrationSession()
    private val headAnchor=HeadAnchor()
    @Volatile private var previewWanted=true
    private var previewInCursor=false
    private var lastPreviewAt=0L
    private var engine=GestureEngine(mode)
    private var generation=0
    @Volatile private var captureGeneration=0
    private val screenOff=object:BroadcastReceiver(){override fun onReceive(context:Context?,intent:Intent?){requestStop()}}
    private val watchdog=object:Runnable{override fun run(){
        if(closing)return
        val a=EyeAccessibility.current
        if(a==null || getSystemService(KeyguardManager::class.java).isKeyguardLocked){requestStop();return}
        if(lastFrame!=0L && SystemClock.elapsedRealtime()-lastFrame>500){
            engine.interrupt();session.interrupt();headAnchor.reset();previewWanted=true
            a.clearGuideFrame()
            if(session.failure==null){
                a.guide(null,session.pose,"Aguardando imagem da câmera",true)
                a.render(if(session.pose!=null)session.target else null,message="Rastreamento pausado",calibration=!session.ready)
            }
        }
        main.postDelayed(this,250)
    }}
    override fun onCreate(){super.onCreate();ContextCompat.registerReceiver(this,screenOff,IntentFilter(Intent.ACTION_SCREEN_OFF),ContextCompat.RECEIVER_NOT_EXPORTED)}
    override fun onStartCommand(intent:Intent?,flags:Int,startId:Int):Int{
        super.onStartCommand(intent,flags,startId)
        if(intent?.action=="STOP"){requestStop();return START_NOT_STICKY}
        if(intent?.action=="PAUSE"){if(!started){requestStop();return START_NOT_STICKY};mode=ControlMode.CURSOR;engine=GestureEngine(mode,dwellMs,stability);notifyStatus();return START_NOT_STICKY}
        try {
            val nm=getSystemService(NotificationManager::class.java)
            nm.createNotificationChannel(NotificationChannel("tracking","EyeMouse ativo",NotificationManager.IMPORTANCE_LOW))
            if(Build.VERSION.SDK_INT>=29)startForeground(1,notification(),ServiceInfo.FOREGROUND_SERVICE_TYPE_CAMERA) else startForeground(1,notification())
            val a=EyeAccessibility.current
            if(a==null || !a.show()){fail("Ative a acessibilidade.");return START_NOT_STICKY}
            mode=runCatching{ControlMode.valueOf(intent?.getStringExtra("mode")?:"CURSOR")}.getOrDefault(ControlMode.CURSOR);dwellMs=(intent?.getLongExtra("dwellMs",1000L)?:1000L).coerceIn(800L,2500L)
            previewInCursor=intent?.getBooleanExtra("previewInCursor",false)==true
            stability=runCatching{StabilityProfile.valueOf(intent?.getStringExtra("stability")?:"STABLE")}.getOrDefault(StabilityProfile.STABLE)
            resetCalibration();notifyStatus()
            if(!started){started=true;startCamera();main.post(watchdog)}
        }catch(e:Exception){fail("Não foi possível iniciar: ${e.message}")}
        return START_NOT_STICKY
    }
    private fun notification():Notification{
        val flags=PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        val open=PendingIntent.getActivity(this,1,Intent(this,MainActivity::class.java),flags)
        fun action(name:String,id:Int)=PendingIntent.getService(this,id,Intent(this,TrackingService::class.java).setAction(name),flags)
        return Notification.Builder(this,"tracking").setSmallIcon(android.R.drawable.ic_menu_camera).setContentTitle("EyeMouse ativo")
            .setContentText(when(mode){ControlMode.CURSOR->"Somente cursor";ControlMode.DWELL->"Clique por fixação";ControlMode.BLINK->"Clique por fechamento voluntário";ControlMode.SCROLL->"Rolagem por olhar"})
            .setOngoing(true).setContentIntent(open).addAction(Notification.Action.Builder(null,"Desativar gestos",action("PAUSE",2)).build())
            .addAction(Notification.Action.Builder(null,"Parar",action("STOP",3)).build()).build()
    }
    private fun notifyStatus(){getSystemService(NotificationManager::class.java).notify(1,notification())}
    private fun resetCalibration(){
        generation++;captureGeneration=generation;session=CalibrationSession();engine=GestureEngine(mode,dwellMs,stability)
        headAnchor.reset();previewWanted=true
        EyeAccessibility.current?.apply{
            clearGuideFrame()
            guide(null,null,"Posicione o rosto e mantenha a cabeça parada",true)
            render(null,message="Alinhamento inicial",calibration=true)
        }
    }
    private fun startCamera(){
        worker.execute{
            try {
                detector=FaceLandmarker.createFromOptions(this,FaceLandmarker.FaceLandmarkerOptions.builder()
                    .setBaseOptions(BaseOptions.builder().setModelAssetPath("face_landmarker.task").build())
                    .setRunningMode(RunningMode.VIDEO).setNumFaces(2).build())
                if(!closing)main.post{if(!closing)bindCamera()}
            }catch(e:Exception){main.post{if(!closing)fail("Modelo indisponível: ${e.message}")}}
        }
    }
    private fun bindCamera(){
        val future=ProcessCameraProvider.getInstance(this)
        future.addListener({
            if(closing)return@addListener
            try{
                val p=future.get();provider=p
                val analysis=ImageAnalysis.Builder().setTargetResolution(Size(640,480))
                    .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST).setOutputImageFormat(ImageAnalysis.OUTPUT_IMAGE_FORMAT_RGBA_8888).build()
                analysis.setAnalyzer(worker){frame->analyze(frame)}
                p.bindToLifecycle(this,CameraSelector.DEFAULT_FRONT_CAMERA,analysis)
            }catch(e:Exception){fail("Câmera indisponível: ${e.message}")}
        },ContextCompat.getMainExecutor(this))
    }
    private fun analyze(frame:ImageProxy){
        var bitmap:Bitmap?=null;var rotated:Bitmap?=null;var mpImage:MPImage?=null
        try{
            if(closing)return
            val epoch=captureGeneration
            val captured=SystemClock.elapsedRealtime()
            val b=frame.toBitmap();bitmap=b
            val matrix=Matrix().apply{postRotate(frame.imageInfo.rotationDegrees.toFloat())}
            val r=Bitmap.createBitmap(b,0,0,b.width,b.height,matrix,true);rotated=r
            val timestamp=maxOf(captured,lastTimestamp+1);lastTimestamp=timestamp
            // Keep MediaPipe bitmap alive until the independent preview has been created.
            val image=BitmapImageBuilder(r).build();mpImage=image
            val result=detector?.detectForVideo(image,timestamp)
            val aspect=r.height.toDouble()/r.width
            val points=result?.faceLandmarks()?.singleOrNull()?.map{P(it.x().toDouble(),it.y().toDouble()*aspect)}
            val observation=points?.let{ l -> FacePose.from(l)?.let{p -> FrameObservation(EyeFeatures.extract(l),p,EyeFeatures.state(l))}}
            // Independent, downsampled preview, limited to ~7 FPS; no image persistence.
            var preview:GuideFrame?=null
            if(previewWanted && captured-lastPreviewAt>=140){
                val w=minOf(r.width,480);val h=(w*aspect).toInt().coerceAtLeast(1)
                val scaled=Bitmap.createScaledBitmap(r,w,h,true)
                val thumb=if(scaled===r)r.copy(Bitmap.Config.ARGB_8888,false) else scaled
                if(thumb!=null){preview=GuideFrame(thumb,points,observation?.pose,aspect);lastPreviewAt=captured}
            }
            main.post{if(!closing && epoch==generation && SystemClock.elapsedRealtime()-captured<350)consume(observation,captured,aspect,preview)}
        }catch(e:Exception){main.post{if(!closing)fail("Erro de análise: ${e.message}")}}
        finally{
            try{mpImage?.close()}finally{
                if(rotated!==bitmap && rotated?.isRecycled==false)rotated?.recycle()
                if(bitmap?.isRecycled==false)bitmap?.recycle()
                frame.close()
            }
        }
    }
    private data class FrameObservation(val gaze:P?,val pose:FacePose,val eyes:EyeState)
    private fun consume(observation:FrameObservation?,now:Long,aspect:Double,preview:GuideFrame?){
        val a=EyeAccessibility.current?:run{requestStop();return}
        val size=a.size()?:return
        lastFrame=now
        if(size.first>=size.second){engine.interrupt();if(lastSize!=null){lastSize=null;resetCalibration()};a.guide(null,null,"",false);a.render(null,message="Volte à orientação vertical");return}
        if(size!=lastSize){lastSize=size;resetCalibration();return}
        if(getSystemService(KeyguardManager::class.java).isKeyguardLocked){requestStop();return}
        session.failure?.let{previewWanted=false;a.guide(null,null,"",false);a.render(null,message=it);return}
        fun guide(hint:String,visible:Boolean=true){
            previewWanted=visible
            a.guide(preview,session.pose,hint,visible)
        }
        if(session.pose==null){
            val p=observation?.pose
            val hint=HeadGuide.initial(p,aspect)
            val open=observation?.eyes==EyeState.OPEN && observation?.gaze!=null
            val ref=headAnchor.update(p?.takeIf{open},aspect,now)
            if(ref!=null){
                session.seedPose(ref)
                guide("Posição gravada. Olhe para o alvo amarelo")
                a.render(session.target,message="Olhe para o ponto 1/"+CalibrationSession.targets.size,calibration=true)
            }else {
                guide(if(hint.isNotEmpty())hint else if(!open)"Abra os olhos e olhe de frente" else "Ótimo! Mantenha a cabeça parada")
                a.render(null,message="Alinhamento inicial",calibration=true)
            }
            return
        }
        val reference=session.pose!!
        if(observation==null || !reference.compatible(observation.pose)){
            engine.interrupt();session.interrupt()
            guide(HeadGuide.recovery(reference,observation?.pose))
            a.render(if(session.ready)null else session.target,message="Alinhe o rosto com a marca azul",calibration=!session.ready)
            return
        }
        if(!session.ready){
            val progress=session.observe(observation.gaze?.takeIf{observation.eyes==EyeState.OPEN}?.let{Observation(it,observation.pose)},now)
            val error=session.failure
            if(error!=null){
                session.quality?.let{q->getSharedPreferences("diagnostics",MODE_PRIVATE).edit().putString("lastCalibration",String.format(java.util.Locale.US,"Reprovada: RMS %.1f%%; pior %.1f%%",q.rms*100,q.worst*100)).apply()}
                guide("",false);a.render(null,message=error);return
            }
            if(session.ready){
                val q=session.quality!!
                val method=if(session.model!!.nonlinear)"curva" else "linear"
                val report=String.format(java.util.Locale.US,"Erro RMS %.1f%%; pior %.1f%% (%s)",q.rms*100,q.worst*100,method)
                getSharedPreferences("diagnostics",MODE_PRIVATE).edit().putString("lastCalibration",report).apply()
                if(!q.gesturesAllowed && mode!=ControlMode.CURSOR){mode=ControlMode.CURSOR;engine=GestureEngine(mode,dwellMs,stability);notifyStatus()}
                guide("Posição correta",previewInCursor && mode==ControlMode.CURSOR)
                Toast.makeText(this,report + if(!q.gesturesAllowed) " • gestos bloqueados" else "",Toast.LENGTH_LONG).show()
                a.render(null,message="Calibração aprovada");return
            }
            guide(if(observation.eyes==EyeState.OPEN)"Posição correta. Olhe para o alvo amarelo" else "Abra os olhos e retome o alvo")
            a.render(session.target,progress,"Olhe para o ponto ${session.index+1}/${CalibrationSession.targets.size}",true)
            return
        }
        guide("Posição correta • olhos ampliados",previewInCursor && mode==ControlMode.CURSOR)
        val output=engine.update(observation.gaze?.let{session.model!!.map(it)},observation.eyes,now)
        a.render(output.point,output.progress,if(mode==ControlMode.SCROLL)"Olhe para cima/baixo; volte ao centro" else "")
        if(SystemClock.elapsedRealtime()-now<250 && !getSystemService(KeyguardManager::class.java).isKeyguardLocked){
            when(output.command){
                Command.TAP->output.point?.let{a.tap(it)}
                Command.SCROLL_UP->a.scroll(true)
                Command.SCROLL_DOWN->a.scroll(false)
                Command.NONE->Unit
            }
        }
    }
    private fun requestStop(){closing=true;engine.interrupt();EyeAccessibility.current?.hide();stopSelf()}
    private fun fail(msg:String){if(closing)return;Toast.makeText(this,msg,Toast.LENGTH_LONG).show();requestStop()}
    override fun onDestroy(){
        closing=true;main.removeCallbacksAndMessages(null);runCatching{unregisterReceiver(screenOff)};provider?.unbindAll();EyeAccessibility.current?.hide()
        worker.execute{detector?.close();detector=null};worker.shutdown();stopForeground(STOP_FOREGROUND_REMOVE);super.onDestroy()
    }
}
