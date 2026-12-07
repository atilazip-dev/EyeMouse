package br.com.eyemouse

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.graphics.*
import android.view.*
import android.view.accessibility.AccessibilityEvent
import android.content.Intent
import android.content.Context

/** Small in-memory camera preview; never written to disk. */
data class GuideFrame(val bitmap:Bitmap,val landmarks:List<P>?,val pose:FacePose?,val aspect:Double)

class EyeAccessibility : AccessibilityService() {
    companion object { var current:EyeAccessibility?=null;private set }
    private var overlay:EyeOverlay?=null
    private val wm get()=getSystemService(WINDOW_SERVICE) as WindowManager
    override fun onServiceConnected(){super.onServiceConnected();current=this}
    override fun onAccessibilityEvent(event:AccessibilityEvent?){}
    override fun onInterrupt(){stopService(Intent(this,TrackingService::class.java));hide()}
    override fun onDestroy(){if(current===this)current=null;stopService(Intent(this,TrackingService::class.java));hide();super.onDestroy()}
    fun show():Boolean {
        if(overlay!=null)return true
        val v=EyeOverlay(this)
        val p=WindowManager.LayoutParams(-1,-1,WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE or WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
            PixelFormat.TRANSLUCENT).apply{gravity=Gravity.TOP or Gravity.LEFT;layoutInDisplayCutoutMode=WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES}
        return try {wm.addView(v,p);overlay=v;true} catch(e:Exception){false}
    }
    fun hide(){overlay?.let{runCatching{wm.removeView(it)}};overlay=null}
    fun size():Pair<Int,Int>?=overlay?.let{if(it.width>0 && it.height>0)Pair(it.width,it.height) else null}
    fun render(p:P?,progress:Double=0.0,message:String="",calibration:Boolean=false){overlay?.apply{point=p;fraction=progress;label=message;calibrating=calibration;invalidate()}}
    fun guide(frame:GuideFrame?,reference:FacePose?,hint:String,visible:Boolean){
        overlay?.apply {
            if(!visible)preview=null else if(frame!=null)preview=frame
            guideVisible=visible;referencePose=reference;guideHint=hint;invalidate()
        }
    }
    fun clearGuideFrame(){overlay?.apply{preview=null;invalidate()}}
    private var gestureBusy=false
    fun tap(p:P):Boolean = gesture(p,p,60)
    fun scroll(up:Boolean):Boolean = gesture(P(.5,if(up).30 else .70),P(.5,if(up).70 else .30),420)
    private fun gesture(from:P,to:P,duration:Long):Boolean {
        if(gestureBusy || !from.finite() || !to.finite())return false
        val v=overlay?:return false
        if(v.width<=0 || v.height<=0)return false
        val location=IntArray(2);v.getLocationOnScreen(location)
        fun x(p:P)=location[0]+p.x.toFloat()*(v.width-1)
        fun y(p:P)=location[1]+p.y.toFloat()*(v.height-1)
        val path=Path().apply{moveTo(x(from),y(from));if(from!=to)lineTo(x(to),y(to))}
        gestureBusy=true
        val accepted=runCatching{dispatchGesture(GestureDescription.Builder().addStroke(GestureDescription.StrokeDescription(path,0,duration)).build(),object:GestureResultCallback(){
            override fun onCompleted(gestureDescription:GestureDescription?){gestureBusy=false}
            override fun onCancelled(gestureDescription:GestureDescription?){gestureBusy=false}
        },null)}.getOrDefault(false)
        if(!accepted)gestureBusy=false
        return accepted
    }
}
private class EyeOverlay(context:Context):View(context){
    var point:P?=null;var fraction=0.0;var label="";var calibrating=false
    var preview:GuideFrame?=null;var referencePose:FacePose?=null
    var guideHint="";var guideVisible=false
    private val paint=Paint(Paint.ANTI_ALIAS_FLAG);private val d=resources.displayMetrics.density
    private val blue=0xff56c8ff.toInt()
    private val green=0xff65e49a.toInt()
    private val orange=0xffffb45b.toInt()
    private fun drawGuide(c:Canvas){
        val panelWidth=minOf(width*.88f,340*d)
        val panelHeight=minOf(height*.30f,232*d)
        val left=(width-panelWidth)/2
        val top=if(calibrating && (point?.y?:0.0)>.52) 42*d else height-panelHeight-36*d
        val panel=RectF(left,top,left+panelWidth,top+panelHeight)
        paint.style=Paint.Style.FILL;paint.color=0xf0182635.toInt()
        c.drawRoundRect(panel,12*d,12*d,paint)
        val frame=preview
        val bodyTop=top+40*d
        val bodyBottom=panel.bottom-24*d
        val availableH=(bodyBottom-bodyTop).coerceAtLeast(1f)
        val cameraWidth=minOf(panelWidth*.43f,availableH*(frame?.bitmap?.let{it.width.toFloat()/it.height}?:.75f))
        val camera=RectF(left+8*d,bodyTop,left+8*d+cameraWidth,bodyBottom)
        val zoom=RectF(camera.right+8*d,bodyTop+18*d,panel.right-8*d,bodyBottom-18*d)
        fun text(value:String,x:Float,y:Float,size:Float,color:Int=Color.WHITE){
            paint.style=Paint.Style.FILL;paint.color=color;paint.textSize=size*d;paint.textAlign=Paint.Align.CENTER
            c.drawText(value,x,y,paint)
        }
        // Wrap the instruction in two lines rather than clipping on narrow screens.
        paint.textSize=12*d
        val lines=mutableListOf<String>();var line=""
        for(word in guideHint.split(" ")){
            val next=if(line.isEmpty())word else "$line $word"
            if(paint.measureText(next)>panelWidth-16*d && line.isNotEmpty()){lines.add(line);line=word}else line=next
        }
        if(line.isNotEmpty())lines.add(line)
        lines.take(2).forEachIndexed{i,t->text(t,panel.centerX(),top+(14+i*14)*d,12f)}
        if(frame==null){text("Aguardando câmera...",panel.centerX(),panel.centerY()+10*d,13f);return}
        fun image(src:Rect?,dst:RectF){
            paint.style=Paint.Style.FILL;paint.color=Color.WHITE;paint.isFilterBitmap=true
            c.save();c.scale(-1f,1f,dst.centerX(),dst.centerY());c.drawBitmap(frame.bitmap,src,dst,paint);c.restore()
        }
        fun x(p:P)=camera.right-p.x.toFloat()*camera.width()
        fun y(p:P)=camera.top+(p.y/frame.aspect).toFloat()*camera.height()
        fun mark(px:Float,py:Float,color:Int,r:Float=3*d){
            paint.style=Paint.Style.STROKE;paint.color=color;paint.strokeWidth=1.6f*d
            c.drawCircle(px,py,r,paint)
        }
        fun pose(p:FacePose,color:Int){
            val u=P(kotlin.math.cos(p.roll),kotlin.math.sin(p.roll))
            val n=P(-u.y,u.x)
            val a=p.center-u*(p.width*.5);val b=p.center+u*(p.width*.5)
            val nose=p.center+u*(p.nose.x*p.width)+n*(p.nose.y*p.width)
            paint.style=Paint.Style.STROKE;paint.strokeWidth=2*d;paint.color=color
            c.drawLine(x(a),y(a),x(b),y(b),paint)
            mark(x(a),y(a),color);mark(x(b),y(b),color);mark(x(nose),y(nose),color)
            val w=(p.width*camera.width()*.84).toFloat()
            val h=w*1.35f
            c.drawOval(x(p.center)-w,y(p.center)-h*.65f,x(p.center)+w,y(p.center)+h*1.35f,paint)
        }
        image(null,camera)
        c.save();c.clipRect(camera)
        val ref=referencePose
        if(ref!=null)pose(ref,blue) else {
            val center=P(.5,frame.aspect*.40)
            paint.style=Paint.Style.STROKE;paint.strokeWidth=2*d;paint.color=blue
            c.drawLine(x(center)-10*d,y(center),x(center)+10*d,y(center),paint)
            c.drawLine(x(center),y(center)-10*d,x(center),y(center)+10*d,paint)
        }
        frame.pose?.let{pose(it,if(ref?.compatible(it)==true)green else orange)}
        val l=frame.landmarks
        if(l!=null && l.size>=478){
            for(i in listOf(468,473))mark(x(l[i]),y(l[i]),green,4*d)
        }
        c.restore()
        text("Olhos ampliados",zoom.centerX(),bodyTop+11*d,11f)
        if(l!=null && l.size>=478 && frame.pose!=null && zoom.height()>0 && zoom.width()>0){
            val w=frame.bitmap.width;val h=frame.bitmap.height
            val pad=frame.pose.width*.15
            val minX=minOf(l[33].x,l[263].x)-pad;val maxX=maxOf(l[33].x,l[263].x)+pad
            val minY=listOf(33,263,159,386,145,374).minOf{l[it].y}-pad*.65
            val maxY=listOf(33,263,159,386,145,374).maxOf{l[it].y}+pad*.65
            val src=Rect((minX*w).toInt().coerceIn(0,w-1),(minY/frame.aspect*h).toInt().coerceIn(0,h-1),
                (maxX*w).toInt().coerceIn(1,w),(maxY/frame.aspect*h).toInt().coerceIn(1,h))
            if(src.width()>1 && src.height()>1){
                val ratio=minOf(zoom.width()/src.width(),zoom.height()/src.height())
                val zw=src.width()*ratio;val zh=src.height()*ratio
                val dst=RectF(zoom.centerX()-zw/2,zoom.centerY()-zh/2,zoom.centerX()+zw/2,zoom.centerY()+zh/2)
                image(src,dst)
                fun zx(p:P)=dst.right-((p.x*w-src.left)/src.width()).toFloat()*dst.width()
                fun zy(p:P)=dst.top+((p.y/frame.aspect*h-src.top)/src.height()).toFloat()*dst.height()
                c.save();c.clipRect(dst)
                for(i in listOf(468,473))mark(zx(l[i]),zy(l[i]),green,4*d)
                c.restore()
            }
        }else text("Sem olhos detectados",zoom.centerX(),zoom.centerY(),10f,orange)
        text(if(ref==null)"Azul: centro de referência" else "Azul: posição gravada",camera.centerX()+panelWidth*.20f,panel.bottom-9*d,10f,blue)
    }
    override fun onDraw(c:Canvas){
        super.onDraw(c)
        if(calibrating)c.drawColor(0xee101923.toInt())
        point?.let { p->
            val x=p.x.toFloat()*(width-1);val y=p.y.toFloat()*(height-1);val r=if(calibrating)14*d else 11*d
            paint.style=Paint.Style.FILL;paint.color=if(calibrating)Color.YELLOW else Color.WHITE;c.drawCircle(x,y,r,paint)
            paint.style=Paint.Style.STROKE;paint.strokeWidth=3*d;paint.color=0xff006ee6.toInt();c.drawCircle(x,y,r,paint)
            paint.color=0xff00b864.toInt();c.drawArc(x-r-5*d,y-r-5*d,x+r+5*d,y+r+5*d,-90f,(360*fraction).toFloat(),false,paint)
        }
        if(label.isNotEmpty()){
            paint.style=Paint.Style.FILL;paint.textSize=14*d;paint.textAlign=Paint.Align.CENTER
            val y=if(calibrating){if(kotlin.math.abs((point?.y?:.5)-.36)<.08)height*.48f else height*.36f} else height*.09f
            paint.color=0xdd101923.toInt();c.drawRoundRect(8*d,y-20*d,width-8*d,y+10*d,8*d,8*d,paint)
            paint.color=Color.WHITE;c.drawText(label,width/2f,y,paint)
        }
        if(guideVisible)drawGuide(c)
    }
}
