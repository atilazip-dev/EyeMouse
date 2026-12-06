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
    private var lastFrame=0L;private var lastSize:Pair<Int,Int>?=null
    private var session=CalibrationSession()
    private var engine=GestureEngine(mode)
    private var generation=0
    @Volatile private var captureGeneration=0
    private val screenOff=object:BroadcastReceiver(){override fun onReceive(context:Context?,intent:Intent?){requestStop()}}
    private val watchdog=object:Runnable{override fun run(){
        if(closing)return
        val a=EyeAccessibility.current
        if(a==null || getSystemService(KeyguardManager::class.java).isKeyguardLocked){requestStop();return}
        if(lastFrame!=0L && SystemClock.elapsedRealtime()-lastFrame>500){engine.interrupt();session.interrupt(); if(session.failure==null)a.render(session.target,message="Aguardando câmera / rosto",calibration=!session.ready)}
        main.postDelayed(this,250)
    }}
    override fun onCreate(){super.onCreate();ContextCompat.registerReceiver(this,screenOff,IntentFilter(Intent.ACTION_SCREEN_OFF),ContextCompat.RECEIVER_NOT_EXPORTED)}
    override fun onStartCommand(intent:Intent?,flags:Int,startId:Int):Int{
        super.onStartCommand(intent,flags,startId)
        if(intent?.action=="STOP"){requestStop();return START_NOT_STICKY}
        if(intent?.action=="PAUSE"){if(!started){requestStop();return START_NOT_STICKY};mode=ControlMode.CURSOR;engine=GestureEngine(mode);notifyStatus();return START_NOT_STICKY}
        try {
            val nm=getSystemService(NotificationManager::class.java)
            nm.createNotificationChannel(NotificationChannel("tracking","EyeMouse ativo",NotificationManager.IMPORTANCE_LOW))
            if(Build.VERSION.SDK_INT>=29)startForeground(1,notification(),ServiceInfo.FOREGROUND_SERVICE_TYPE_CAMERA) else startForeground(1,notification())
            val a=EyeAccessibility.current
            if(a==null || !a.show()){fail("Ative a acessibilidade.");return START_NOT_STICKY}
            mode=runCatching{ControlMode.valueOf(intent?.getStringExtra("mode")?:"CURSOR")}.getOrDefault(ControlMode.CURSOR);dwellMs=(intent?.getLongExtra("dwellMs",1000L)?:1000L).coerceIn(800L,2500L);resetCalibration();notifyStatus()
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
        generation++;captureGeneration=generation;session=CalibrationSession();engine=GestureEngine(mode,dwellMs)
        EyeAccessibility.current?.render(session.target,message="Olhe para o ponto 1/${CalibrationSession.targets.size}",calibration=true)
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
        var bitmap:Bitmap?=null;var rotated:Bitmap?=null
        try{
            if(closing)return
            val epoch=captureGeneration
            val captured=SystemClock.elapsedRealtime()
            val b=frame.toBitmap();bitmap=b
            val matrix=Matrix().apply{postRotate(frame.imageInfo.rotationDegrees.toFloat())}
            val r=Bitmap.createBitmap(b,0,0,b.width,b.height,matrix,true);rotated=r
            val timestamp=maxOf(captured,lastTimestamp+1);lastTimestamp=timestamp
            val image=BitmapImageBuilder(r).build()
            val result=try{detector?.detectForVideo(image,timestamp)}finally{image.close()}
            val points=result?.faceLandmarks()?.singleOrNull()?.map{P(it.x().toDouble(),it.y().toDouble()*r.height/r.width)}
            val observation=points?.let{ l -> FacePose.from(l)?.let{p -> FrameObservation(EyeFeatures.extract(l),p,EyeFeatures.state(l))}}
            main.post{if(!closing && epoch==generation && SystemClock.elapsedRealtime()-captured<350)consume(observation,captured)}
        }catch(e:Exception){main.post{if(!closing)fail("Erro de análise: ${e.message}")}}
        finally{if(rotated!==bitmap)rotated?.recycle();bitmap?.recycle();frame.close()}
    }
    private data class FrameObservation(val gaze:P?,val pose:FacePose,val eyes:EyeState)
    private fun consume(observation:FrameObservation?,now:Long){
        val a=EyeAccessibility.current?:run{requestStop();return}
        val size=a.size()?:return
        lastFrame=now
        if(size.first>=size.second){engine.interrupt();if(lastSize!=null){lastSize=null;resetCalibration()};a.render(null,message="Volte à orientação vertical");return}
        if(size!=lastSize){lastSize=size;resetCalibration();return}
        if(getSystemService(KeyguardManager::class.java).isKeyguardLocked){requestStop();return}
        session.failure?.let{a.render(null,message=it);return}
        if(observation==null || session.pose?.compatible(observation.pose)==false){
            engine.interrupt();session.interrupt()
            a.render(session.target,message=if(observation==null)"Posicione o rosto e abra os olhos" else "Retorne à posição calibrada",calibration=!session.ready);return
        }
        if(!session.ready){
            val progress=session.observe(observation.gaze?.takeIf{observation.eyes==EyeState.OPEN}?.let{Observation(it,observation.pose)},now)
            val error=session.failure
            if(error!=null){a.render(null,message=error);return}
            if(session.ready){a.render(null,message="Calibração aprovada");return}
            a.render(session.target,progress,"Olhe para o ponto ${session.index+1}/${CalibrationSession.targets.size}",true)
            return
        }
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
