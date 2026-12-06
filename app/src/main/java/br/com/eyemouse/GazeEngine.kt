package br.com.eyemouse

import kotlin.math.*

data class P(val x: Double, val y: Double) {
    operator fun plus(p: P) = P(x+p.x,y+p.y)
    operator fun minus(p: P) = P(x-p.x,y-p.y)
    operator fun times(k: Double) = P(x*k,y*k)
    fun distance(p: P) = hypot(x-p.x,y-p.y)
    fun finite() = x.isFinite() && y.isFinite()
    fun clamp() = P(x.coerceIn(0.0,1.0),y.coerceIn(0.0,1.0))
}

object EyeFeatures {
    fun state(l:List<P>):EyeState {
        if(l.size<478 || l.any{!it.finite()})return EyeState.UNKNOWN
        fun opening(a:Int,b:Int,top:Int,bottom:Int):Double? {
            val v=l[b]-l[a];val w=hypot(v.x,v.y);if(w<.008)return null
            val d=l[bottom]-l[top];return abs(d.x*(-v.y)+d.y*v.x)/(w*w)
        }
        val a=opening(33,133,159,145)?:return EyeState.UNKNOWN
        val b=opening(362,263,386,374)?:return EyeState.UNKNOWN
        return when {a<.065 && b<.065 -> EyeState.CLOSED; a>=.095 && b>=.095 -> EyeState.OPEN; a<.095 && b<.095 -> EyeState.TRANSITION;else -> EyeState.UNKNOWN}
    }

    // Project the iris into a local eye coordinate system; normalize by eye width.
    private fun eye(l: List<P>, a: Int, b: Int, top: Int, bottom: Int, iris: Int): P? {
        val left = l[a]; val right = l[b]; val v = right-left
        val w = hypot(v.x,v.y); if (w < 0.008) return null
        val u = v*(1/w); val n = P(-u.y,u.x)
        fun dot(p: P,q: P) = p.x*q.x+p.y*q.y
        val opening = abs(dot(l[bottom]-l[top],n))/w
        if (opening < 0.095) return null // closed or occluded eye
        val delta = l[iris]-(left+right)*0.5
        return P(dot(delta,u)/w,dot(delta,n)/w).takeIf { it.finite() && abs(it.x)<0.65 && abs(it.y)<0.5 }
    }
    fun extract(l: List<P>): P? {
        if(l.size<478 || l.any { !it.finite() }) return null
        val a=eye(l,33,133,159,145,468) ?: return null
        val b=eye(l,362,263,386,374,473) ?: return null
        return (a+b)*0.5
    }
}

class Calibration private constructor(private val cx: DoubleArray, private val cy: DoubleArray) {
    fun map(p: P) = P(cx[0]+cx[1]*p.x+cx[2]*p.y,cy[0]+cy[1]*p.x+cy[2]*p.y)
    companion object {
        fun fit(samples: List<Pair<P,P>>): Calibration? {
            if(samples.size<5 || samples.any{ !it.first.finite() || !it.second.finite() }) return null
            val a = Array(3){DoubleArray(3)}; val bx=DoubleArray(3); val by=DoubleArray(3)
            for((p,t) in samples){ val f=doubleArrayOf(1.0,p.x,p.y); for(i in 0..2){bx[i]+=f[i]*t.x;by[i]+=f[i]*t.y;for(j in 0..2)a[i][j]+=f[i]*f[j]} }
            fun solve(b: DoubleArray): DoubleArray? {
                val m=Array(3){i->DoubleArray(4){j->if(j==3)b[i] else a[i][j]}}
                for(i in 0..2){val k=(i..2).maxByOrNull{abs(m[it][i])}!!;if(abs(m[k][i])<1e-8)return null
                    val tmp=m[i];m[i]=m[k];m[k]=tmp; val d=m[i][i];for(j in i..3)m[i][j]/=d
                    for(r in 0..2)if(r!=i){val f=m[r][i];for(j in i..3)m[r][j]-=f*m[i][j]}}
                return DoubleArray(3){m[it][3]}
            }
            val c=Calibration(solve(bx)?:return null,solve(by)?:return null)
            val error=sqrt(samples.map{c.map(it.first).distance(it.second).pow(2)}.average())
            return c.takeIf{error.isFinite() && error<0.15 && hypot(it.cx[1],it.cx[2])<150 && hypot(it.cy[1],it.cy[2])<150}
        }
    }
}

data class Cursor(val p: P, val progress: Double, val click: Boolean)
class DwellEngine(private val delayMs: Long=1000, private val radius: Double=0.035) {
    private var filtered: P?=null; private var anchor: P?=null; private var since=0L;private var last=0L
    private var clicked: P?=null; private var inhibitedUntil=0L
    fun reset(){filtered=null;anchor=null;since=0;last=0} // preserve rearm after tracking loss
    fun update(raw: P, now: Long, enabled: Boolean): Cursor? {
        if(!raw.finite()){reset();return null}
        if(last!=0L && (now<=last || now-last>350))reset()
        val p=(filtered?.let{it*0.65+raw.clamp()*0.35}?:raw.clamp());filtered=p;last=now
        if(clicked?.let{p.distance(it)>radius*2}==true)clicked=null
        if(!enabled || now<inhibitedUntil || clicked!=null){anchor=null;return Cursor(p,0.0,false)}
        if(anchor==null || p.distance(anchor!!)>radius){anchor=p;since=now}
        val progress=((now-since).toDouble()/delayMs).coerceIn(0.0,1.0)
        if(progress>=1.0){clicked=p;inhibitedUntil=now+900;anchor=null;return Cursor(p,1.0,true)}
        return Cursor(p,progress,false)
    }
}
