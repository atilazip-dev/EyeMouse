package br.com.eyemouse

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.graphics.*
import android.view.*
import android.view.accessibility.AccessibilityEvent
import android.content.Intent
import android.content.Context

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
    private val paint=Paint(Paint.ANTI_ALIAS_FLAG);private val d=resources.displayMetrics.density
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
            val y=if(calibrating)height*0.36f else height*0.09f
            paint.color=0xdd101923.toInt();c.drawRoundRect(8*d,y-20*d,width-8*d,y+10*d,8*d,8*d,paint)
            paint.color=Color.WHITE;c.drawText(label,width/2f,y,paint)
        }
    }
}
