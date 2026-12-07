package br.com.eyemouse

import android.Manifest
import android.content.pm.PackageManager
import android.graphics.*
import android.os.*
import android.util.Size
import android.view.WindowManager
import android.widget.*
import androidx.activity.ComponentActivity
import androidx.camera.core.*
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.core.content.ContextCompat
import com.google.mediapipe.framework.image.BitmapImageBuilder
import com.google.mediapipe.framework.image.MPImage
import com.google.mediapipe.tasks.core.BaseOptions
import com.google.mediapipe.tasks.vision.core.RunningMode
import com.google.mediapipe.tasks.vision.facelandmarker.FaceLandmarker
import java.net.InetSocketAddress
import java.net.Socket
import java.util.Locale
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicReference
import kotlin.math.*

/** USB transport through adb reverse. Only numerical gaze data; no images or commands. */
internal class DesktopLink(private val token:String,private val status:(String,Boolean)->Unit){
    private data class Sample(val gaze:P?,val timestamp:Long)
    private val closed=AtomicBoolean(false)
    private val latest=AtomicReference<Sample?>(null)
    @Volatile private var socket:Socket?=null
    private val thread=Thread({run()},"EyeMouse-USB")
    fun start(){thread.start()}
    fun sample(gaze:P?,timestamp:Long){
        if(!closed.get())latest.set(Sample(gaze?.takeIf{it.finite()},timestamp))
    }
    fun close(){
        closed.set(true);latest.set(null);runCatching{socket?.close()};thread.interrupt()
    }
    private fun run(){
        try {
            Socket().use { s ->
                socket=s
                if(closed.get())return
                s.connect(InetSocketAddress("127.0.0.1",8765),3000)
                s.soTimeout=3000;s.tcpNoDelay=true
                val writer=s.getOutputStream().bufferedWriter(Charsets.UTF_8)
                writer.write("{\"v\":1,\"token\":\"$token\"}\n");writer.flush()
                val response=s.getInputStream().bufferedReader(Charsets.UTF_8).readLine()
                check(response=="OK"){"Pareamento recusado"}
                status("USB conectado. Calibre no monitor.",true)
                var lastSent=0L
                while(!closed.get()){
                    val now=SystemClock.elapsedRealtime()
                    val sample=latest.getAndSet(null)
                    if(sample!=null || now-lastSent>=280){
                        val p=sample?.takeIf{now-it.timestamp in 0L..250L}?.gaze?.takeIf{abs(it.x)<=.65 && abs(it.y)<=.5}
                        val msg=if(p==null) "{\"valid\":false}\n" else String.format(Locale.US,"{\"valid\":true,\"x\":%.8f,\"y\":%.8f}\n",p.x,p.y)
                        writer.write(msg);writer.flush();lastSent=now
                    }
                    Thread.sleep(40)
                }
            }
        } catch(e:Exception) {
            if(!closed.get())status("USB desconectado. Confira o código e o adb reverse.",false)
        } finally {
            socket=null
        }
    }
}

/** Phone remains on this screen; it does not inject local Android gestures in desktop mode. */
class DesktopActivity:ComponentActivity(){
    private lateinit var token:EditText
    private lateinit var status:TextView
    private lateinit var hint:TextView
    private lateinit var image:ImageView
    private var session:Session?=null
    private val main=Handler(Looper.getMainLooper())
    override fun onCreate(savedInstanceState:Bundle?){
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        val d=resources.displayMetrics.density
        val root=LinearLayout(this).apply{orientation=LinearLayout.VERTICAL;setPadding((16*d).toInt(),(12*d).toInt(),(16*d).toInt(),(12*d).toInt())}
        fun label(s:String,size:Float)=TextView(this).apply{text=s;textSize=size;setPadding(0,6,0,6)}
        fun button(s:String,action:()->Unit)=Button(this).apply{text=s;setOnClickListener{action()}}
        root.addView(label("EyeMouse Desktop",25f))
        root.addView(label("Posicione o celular abaixo do monitor, com a câmera voltada para seu rosto. Não olhe para os alvos no celular: calibre no computador.",14f))
        token=EditText(this).apply{hint="Código exibido no computador";isSingleLine=true}
        root.addView(token)
        root.addView(button("Conectar via USB"){begin()})
        root.addView(button("Parar / reposicionar"){stop();status.text="Parado. Reconecte e recalibre no monitor."})
        status=label("Aguardando conexão USB.",15f);root.addView(status)
        hint=label("A câmera ficará ativa apenas durante esta tela.",15f);root.addView(hint)
        image=ImageView(this).apply{scaleType=ImageView.ScaleType.FIT_CENTER;scaleX=-1f;setBackgroundColor(Color.rgb(16,25,35))}
        root.addView(image,LinearLayout.LayoutParams(-1,0,1f))
        setContentView(root)
    }
    private fun begin(){
        if(session!=null)return
        val code=token.text.toString().trim().lowercase(Locale.US)
        if(!code.matches(Regex("[0-9a-f]{8}"))){status.text="Informe os oito caracteres do computador.";return}
        if(checkSelfPermission(Manifest.permission.CAMERA)!=PackageManager.PERMISSION_GRANTED){requestPermissions(arrayOf(Manifest.permission.CAMERA),7);return}
        val s=Session(code);session=s;status.text="Conectando...";s.start()
    }
    override fun onRequestPermissionsResult(requestCode:Int,permissions:Array<out String>,grantResults:IntArray){
        super.onRequestPermissionsResult(requestCode,permissions,grantResults)
        if(requestCode==7 && grantResults.firstOrNull()==PackageManager.PERMISSION_GRANTED)begin()
    }
    private fun stop(){val s=session;session=null;s?.stop();image.setImageDrawable(null);hint.text="Câmera parada."}
    override fun onPause(){stop();status.text="Parado. Reconecte para usar o computador.";super.onPause()}
    override fun onDestroy(){stop();super.onDestroy()}
    private inner class Session(code:String){
        private val worker=Executors.newSingleThreadExecutor()
        @Volatile private var closed=false
        private var provider:ProcessCameraProvider?=null
        private var detector:FaceLandmarker?=null
        private var timestamp=0L
        private var previewAt=0L
        private val anchor=HeadAnchor()
        private var reference:FacePose?=null
        private val link=DesktopLink(code){message,ok->
            main.post {
                if(session===this && !closed){
                    status.text=message
                    if(!ok)this@DesktopActivity.stop()
                    else startCamera()
                }
            }
        }
        fun start(){link.start()}
        private fun startCamera(){
            if(closed)return
            worker.execute{
                try{
                    detector=FaceLandmarker.createFromOptions(this@DesktopActivity,FaceLandmarker.FaceLandmarkerOptions.builder()
                        .setBaseOptions(BaseOptions.builder().setModelAssetPath("face_landmarker.task").build())
                        .setRunningMode(RunningMode.VIDEO).setNumFaces(2).build())
                    main.post{if(!closed && session===this)bind()}
                }catch(e:Exception){fail("Modelo indisponível: ${e.message}")}
            }
        }
        private fun bind(){
            val future=ProcessCameraProvider.getInstance(this@DesktopActivity)
            future.addListener({
                if(closed || session!==this)return@addListener
                try{
                    val p=future.get();provider=p
                    val analysis=ImageAnalysis.Builder().setTargetResolution(Size(640,480))
                        .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
                        .setOutputImageFormat(ImageAnalysis.OUTPUT_IMAGE_FORMAT_RGBA_8888).build()
                    analysis.setAnalyzer(worker){analyze(it)}
                    p.bindToLifecycle(this@DesktopActivity,CameraSelector.DEFAULT_FRONT_CAMERA,analysis)
                }catch(e:Exception){fail("Câmera indisponível: ${e.message}")}
            },ContextCompat.getMainExecutor(this@DesktopActivity))
        }
        private fun analyze(frame:ImageProxy){
            var source:Bitmap?=null;var rotated:Bitmap?=null;var mpImage:MPImage?=null
            try{
                if(closed)return
                val now=SystemClock.elapsedRealtime()
                val b=frame.toBitmap();source=b
                val matrix=Matrix().apply{postRotate(frame.imageInfo.rotationDegrees.toFloat())}
                val r=Bitmap.createBitmap(b,0,0,b.width,b.height,matrix,true);rotated=r
                val mp=BitmapImageBuilder(r).build();mpImage=mp
                timestamp=maxOf(now,timestamp+1)
                val result=detector?.detectForVideo(mp,timestamp)
                val aspect=r.height.toDouble()/r.width
                val points=result?.faceLandmarks()?.singleOrNull()?.map{P(it.x().toDouble(),it.y().toDouble()*aspect)}
                val pose=points?.let{FacePose.from(it)}
                val gaze=points?.takeIf{EyeFeatures.state(it)==EyeState.OPEN}?.let{EyeFeatures.extract(it)}
                if(reference==null)reference=anchor.update(pose?.takeIf{gaze!=null},aspect,now)
                val ref=reference
                val valid=ref!=null && pose!=null && ref.compatible(pose) && gaze!=null
                link.sample(if(valid)gaze else null,now)
                val message=when{
                    ref==null->HeadGuide.initial(pose,aspect).ifEmpty{if(gaze==null)"Abra os olhos e centralize o rosto" else "Mantenha a cabeça parada para gravar a posição"}
                    pose==null || !ref.compatible(pose)->HeadGuide.recovery(ref,pose)
                    gaze==null->"Abra os olhos para recuperar"
                    else->"Posição correta • olhe para o monitor"
                }
                if(now-previewAt>=140){
                    previewAt=now
                    val w=minOf(r.width,480);val h=(w*aspect).toInt().coerceAtLeast(1)
                    val thumb=Bitmap.createBitmap(w,h,Bitmap.Config.ARGB_8888)
                    val c=Canvas(thumb);val paint=Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
                    c.drawBitmap(r,null,Rect(0,0,w,h),paint)
                    fun x(p:P)=p.x.toFloat()*w
                    fun y(p:P)=(p.y/aspect).toFloat()*h
                    fun outline(p:FacePose,color:Int){
                        val u=P(cos(p.roll),sin(p.roll));val n=P(-u.y,u.x)
                        val a=p.center-u*(p.width*.5);val z=p.center+u*(p.width*.5)
                        val nose=p.center+u*(p.nose.x*p.width)+n*(p.nose.y*p.width)
                        paint.color=color;paint.style=Paint.Style.STROKE;paint.strokeWidth=2.5f
                        c.drawLine(x(a),y(a),x(z),y(z),paint)
                        for(q in listOf(a,z,nose))c.drawCircle(x(q),y(q),5f,paint)
                        val radius=(p.width*w*.84).toFloat()
                        c.drawOval(x(p.center)-radius,y(p.center)-radius*.88f,x(p.center)+radius,y(p.center)+radius*1.82f,paint)
                    }
                    ref?.let{outline(it,0xff56c8ff.toInt())}
                    pose?.let{outline(it,if(valid)0xff65e49a.toInt() else 0xffffb45b.toInt())}
                    if(points!=null && points.size>=478){
                        paint.color=Color.GREEN;paint.style=Paint.Style.STROKE;paint.strokeWidth=2f
                        for(i in listOf(468,473))c.drawCircle(x(points[i]),y(points[i]),5f,paint)
                    }
                    main.post{
                        if(!closed && session===this && SystemClock.elapsedRealtime()-now<600){image.setImageBitmap(thumb);hint.text=message}
                        else thumb.recycle()
                    }
                }
            }catch(e:Exception){fail("Falha na câmera: ${e.message}")}
            finally{
                try{mpImage?.close()}finally{
                    if(rotated!==source && rotated?.isRecycled==false)rotated?.recycle()
                    if(source?.isRecycled==false)source?.recycle()
                    frame.close()
                }
            }
        }
        private fun fail(msg:String){main.post{if(session===this && !closed){status.text=msg;this@DesktopActivity.stop()}}}
        fun stop(){
            if(closed)return
            closed=true;link.close();provider?.unbindAll()
            worker.execute{detector?.close();detector=null};worker.shutdown()
        }
    }
}
