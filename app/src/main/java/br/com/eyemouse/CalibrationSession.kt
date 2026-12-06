package br.com.eyemouse

import kotlin.math.*

// Geometry in aspect-corrected camera coordinates, not a physical head-pose estimate.
data class FacePose(val center: P, val width: Double, val roll: Double, val nose: P) {
    fun compatible(other: FacePose): Boolean = width > 0 && other.width > 0 &&
        center.distance(other.center) <= width * .16 &&
        abs(ln(other.width / width)) <= .16 &&
        abs(atan2(sin(other.roll-roll),cos(other.roll-roll))) <= .15 &&
        nose.distance(other.nose) <= .10
    companion object {
        fun from(l: List<P>): FacePose? {
            if(l.size<478 || l.any{!it.finite()})return null
            val a=l[33]; val b=l[263]; val v=b-a; val w=hypot(v.x,v.y)
            if(w<.035)return null
            val u=v*(1/w); val n=P(-u.y,u.x); val c=(a+b)*.5; val delta=l[1]-c
            return FacePose(c,w,atan2(v.y,v.x),P((delta.x*u.x+delta.y*u.y)/w,(delta.x*n.x+delta.y*n.y)/w))
        }
    }
}
data class Observation(val gaze:P,val pose:FacePose)
data class CalibrationQuality(val rms:Double,val worst:Double){
    val accepted get()=rms<=.12 && worst<=.19
    companion object {
        fun measure(model:Calibration,samples:List<Pair<P,P>>):CalibrationQuality? {
            if(samples.size<4 || samples.any{!it.first.finite()||!it.second.finite()})return null
            val errors=samples.map{model.map(it.first).distance(it.second)}
            if(errors.any{!it.isFinite()})return null
            return CalibrationQuality(sqrt(errors.map{it*it}.average()),errors.maxOrNull()!!)
        }
    }
}

class CalibrationSession {
    companion object {
        val training=listOf(P(.5,.5),P(.15,.18),P(.85,.18),P(.85,.82),P(.15,.82),P(.5,.18),P(.85,.5),P(.5,.82),P(.15,.5))
        val validation=listOf(P(.32,.34),P(.68,.66),P(.68,.34),P(.32,.66))
        val targets=training+validation
    }
    private val pairs=mutableListOf<Pair<P,P>>()
    private val samples=mutableListOf<P>()
    private var start:Long?=null
    private var last:Long?=null
    var pose:FacePose?=null;private set
    var model:Calibration?=null;private set
    var quality:CalibrationQuality?=null;private set
    var failure:String?=null;private set
    val ready get()=quality?.accepted==true && model!=null && failure==null
    val index get()=pairs.size
    val target get()=targets.getOrNull(index)
    fun interrupt(){start=null;last=null;samples.clear()}
    fun observe(o:Observation?,now:Long):Double {
        if(failure!=null || ready)return 0.0
        if(o==null || !o.gaze.finite()){interrupt();return 0.0}
        if(pose==null)pose=o.pose
        if(pose?.compatible(o.pose)!=true){interrupt();return 0.0}
        if(last?.let{now<=it || now-it>350}==true)interrupt()
        last=now
        if(start==null)start=now
        val elapsed=now-start!!
        if(elapsed>=650 && samples.size<180)samples.add(o.gaze)
        if(elapsed>8000){failure="Poucas amostras. Reinicie a calibração.";return 0.0}
        if(elapsed>=1800 && samples.size>=8){
            fun median(x:List<Double>)=x.sorted().let{(it[(it.size-1)/2]+it[it.size/2])/2}
            val center=P(median(samples.map{it.x}),median(samples.map{it.y}))
            val dispersion=median(samples.map{it.distance(center)})
            if(dispersion>.025){interrupt();return 0.0}
            pairs.add(center to target!!);interrupt()
            if(index==training.size){model=Calibration.fit(pairs);if(model==null)failure="Calibração inconsistente. Reinicie."}
            if(index==targets.size){quality=CalibrationQuality.measure(model!!,pairs.drop(training.size));if(quality?.accepted!=true)failure="Precisão insuficiente. Recalibre."}
            return 0.0
        }
        return (elapsed/1800.0).coerceIn(0.0,1.0)
    }
}
