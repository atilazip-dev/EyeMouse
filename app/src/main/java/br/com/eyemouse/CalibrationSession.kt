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

/** Instructions refer to the mirrored preview, not raw sensor coordinates. */
object HeadGuide {
    fun initial(p:FacePose?,aspect:Double):String {
        if(p==null)return "Centralize o rosto na câmera"
        if(p.width<.12)return "Aproxime o rosto um pouco"
        if(p.width>.60)return "Afaste o rosto um pouco"
        if(p.center.x<.22)return "Mova o rosto para a esquerda na imagem"
        if(p.center.x>.78)return "Mova o rosto para a direita na imagem"
        if(p.center.y<aspect*.14)return "Mova o rosto para baixo na imagem"
        if(p.center.y>aspect*.72)return "Mova o rosto para cima na imagem"
        if(abs(p.roll)>.18)return "Endireite a cabeça"
        if(abs(p.nose.x)>.22)return "Olhe de frente para a câmera"
        return ""
    }
    fun recovery(reference:FacePose,current:FacePose?):String {
        if(current==null)return "Volte a mostrar o rosto na câmera"
        if(reference.compatible(current))return "Posição correta"
        val delta=current.center-reference.center
        if(hypot(delta.x,delta.y)>reference.width*.16){
            return if(abs(delta.x)>=abs(delta.y)){
                if(delta.x>0)"Mova o rosto para a direita na imagem" else "Mova o rosto para a esquerda na imagem"
            }else if(delta.y>0)"Mova o rosto para cima na imagem" else "Mova o rosto para baixo na imagem"
        }
        if(current.width<reference.width*exp(-.16))return "Aproxime o rosto um pouco"
        if(current.width>reference.width*exp(.16))return "Afaste o rosto um pouco"
        if(abs(atan2(sin(current.roll-reference.roll),cos(current.roll-reference.roll)))>.15)return "Incline até alinhar as linhas dos olhos"
        return "Alinhe o nariz com a marca azul"
    }
}

/** Wait for a stable initial pose before locking the personal reference. */
class HeadAnchor(private val durationMs:Long=700){
    private var candidate:FacePose?=null
    private var since=0L
    private var last:Long?=null
    fun reset(){candidate=null;last=null;since=0}
    fun update(p:FacePose?,aspect:Double,now:Long):FacePose? {
        if(HeadGuide.initial(p,aspect).isNotEmpty()){reset();return null}
        val current=p?:return null
        if(last?.let{now<=it || now-it>350}==true)reset()
        last=now
        val c=candidate
        if(c==null || !c.compatible(current) || c.center.distance(current.center)>c.width*.06 || abs(ln(current.width/c.width))>.07 || abs(current.roll-c.roll)>.07 || c.nose.distance(current.nose)>.05){
            candidate=current;since=now;return null
        }
        return if(now-since>=durationMs)current else null
    }
}

data class Observation(val gaze:P,val pose:FacePose)
data class CalibrationQuality(val rms:Double,val worst:Double){
    val accepted get()=rms<=.12 && worst<=.19
    val gesturesAllowed get()=rms<=.06 && worst<=.10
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
        val validation=listOf(P(.32,.34),P(.68,.66),P(.68,.34),P(.32,.66),P(.08,.5),P(.92,.5),P(.5,.08),P(.5,.92))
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
    fun seedPose(reference:FacePose){if(pose==null && pairs.isEmpty()){pose=reference;interrupt()}}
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
