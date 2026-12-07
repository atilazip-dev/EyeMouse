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

class Calibration private constructor(
    private val affineX: DoubleArray, private val affineY: DoubleArray,
    private val center: P = P(0.0,0.0), private val scale: P = P(1.0,1.0),
    private val quadX: DoubleArray? = null, private val quadY: DoubleArray? = null,
    private val low: P = P(-2.0,-2.0), private val high: P = P(2.0,2.0)
) {
    val nonlinear get()=quadX!=null
    fun map(p:P):P {
        fun eval(c:DoubleArray,x:Double,y:Double)=c[0]+c[1]*x+c[2]*y
        val affine=P(eval(affineX,p.x,p.y),eval(affineY,p.x,p.y))
        if(quadX==null || quadY==null)return affine
        // Beyond observed input range extend the affine part, freezing the nonlinear correction.
        val x=((p.x-center.x)/scale.x).coerceIn(low.x,high.x)
        val y=((p.y-center.y)/scale.y).coerceIn(low.y,high.y)
        val v=doubleArrayOf(1.0,x,y,x*x,x*y,y*y)
        fun correction(c:DoubleArray)=v.indices.sumOf{v[it]*c[it]}
        return affine+P(correction(quadX),correction(quadY))
    }
    companion object {
        private fun solve(a:Array<DoubleArray>,b:DoubleArray):DoubleArray? {
            val n=b.size
            val m=Array(n){i->DoubleArray(n+1){j->if(j==n)b[i] else a[i][j]}}
            for(i in 0 until n){
                val k=(i until n).maxByOrNull{abs(m[it][i])}!!
                if(abs(m[k][i])<1e-8)return null
                val tmp=m[i];m[i]=m[k];m[k]=tmp
                val d=m[i][i];for(j in i..n)m[i][j]/=d
                for(r in 0 until n)if(r!=i){val v=m[r][i];for(j in i..n)m[r][j]-=v*m[i][j]}
            }
            return DoubleArray(n){m[it][n]}.takeIf{it.all{v->v.isFinite()}}
        }
        private fun regression(rows:List<DoubleArray>,targets:List<P>,ridge:Double=0.0):Pair<DoubleArray,DoubleArray>? {
            val n=rows.first().size;val a=Array(n){DoubleArray(n)};val bx=DoubleArray(n);val by=DoubleArray(n)
            for((k,f) in rows.withIndex())for(i in 0 until n){
                bx[i]+=f[i]*targets[k].x;by[i]+=f[i]*targets[k].y
                for(j in 0 until n)a[i][j]+=f[i]*f[j]
            }
            for(i in 3 until n)a[i][i]+=ridge
            return (solve(a,bx)?:return null) to (solve(a,by)?:return null)
        }
        private fun affine(samples:List<Pair<P,P>>):Calibration? {
            val c=regression(samples.map{doubleArrayOf(1.0,it.first.x,it.first.y)},samples.map{it.second})?:return null
            if(hypot(c.first[1],c.first[2])>=150 || hypot(c.second[1],c.second[2])>=150)return null
            return Calibration(c.first,c.second)
        }
        private fun quadratic(samples:List<Pair<P,P>>):Calibration? {
            val a=affine(samples)?:return null
            val center=P(samples.map{it.first.x}.average(),samples.map{it.first.y}.average())
            val scale=P(sqrt(samples.map{(it.first.x-center.x).pow(2)}.average()),sqrt(samples.map{(it.first.y-center.y).pow(2)}.average()))
            if(scale.x<.002 || scale.y<.002)return null
            val pts=samples.map{P((it.first.x-center.x)/scale.x,(it.first.y-center.y)/scale.y)}
            val rows=pts.map{doubleArrayOf(1.0,it.x,it.y,it.x*it.x,it.x*it.y,it.y*it.y)}
            val residuals=samples.map{it.second-a.map(it.first)}
            val q=regression(rows,residuals,.08)?:return null
            val low=P(pts.minOf{it.x},pts.minOf{it.y});val high=P(pts.maxOf{it.x},pts.maxOf{it.y})
            val model=Calibration(a.affineX,a.affineY,center,scale,q.first,q.second,low,high)
            // Bound correction across observed domain, not only training samples.
            for(i in 0..8)for(j in 0..8){
                val p=P(center.x+scale.x*(low.x+(high.x-low.x)*i/8),center.y+scale.y*(low.y+(high.y-low.y)*j/8))
                if(model.map(p).distance(a.map(p))>.35)return null
            }
            return model
        }
        private fun error(model:Calibration,samples:List<Pair<P,P>>)=sqrt(samples.map{model.map(it.first).distance(it.second).pow(2)}.average())
        private fun crossValidate(samples:List<Pair<P,P>>,nonlinear:Boolean):Double {
            val errors=samples.indices.map{i->
                val train=samples.filterIndexed{j,_->i!=j}
                val m=(if(nonlinear)quadratic(train) else affine(train))?:return Double.POSITIVE_INFINITY
                m.map(samples[i].first).distance(samples[i].second)
            }
            return sqrt(errors.map{it*it}.average())
        }
        fun fit(samples:List<Pair<P,P>>):Calibration? {
            if(samples.size<5 || samples.any{!it.first.finite() || !it.second.finite()})return null
            val a=affine(samples)?:return null
            if(samples.size>=9){
                val q=quadratic(samples)
                if(q!=null){
                    val ae=crossValidate(samples,false);val qe=crossValidate(samples,true)
                    if(qe.isFinite() && qe<.15 && qe<ae*.75 && ae-qe>.012 && error(q,samples)<.15)return q
                }
            }
            return a.takeIf{error(it,samples)<.15}
        }
    }
}

/** Time-based adaptive low-pass filter; used only in cursor mode in this release. */
enum class StabilityProfile(val lock:Double,val release:Double){
    STABLE(.025,.050), BALANCED(.015,.032), RESPONSIVE(.008,.018)
}

/** Median-of-three, hysteresis and time-based smoothing. Only for pointer output. */
class AdaptiveCursor(private val profile:StabilityProfile=StabilityProfile.STABLE) {
    private var previous:P?=null
    private var time:Long?=null
    private val history=ArrayDeque<P>()
    private var moving=false
    private var pending:P?=null
    fun reset(){previous=null;time=null;history.clear();moving=false;pending=null}
    fun update(raw:P,now:Long):P {
        require(raw.finite())
        val p=raw.clamp();val old=previous;val last=time
        if(old==null || last==null || now<=last || now-last>250){
            reset();repeat(3){history.addLast(p)};previous=p;time=now;return p
        }
        history.removeFirst();history.addLast(p)
        val target=P(history.map{it.x}.sorted()[1],history.map{it.y}.sorted()[1])
        val distance=target.distance(old)
        time=now
        if(!moving){
            if(distance<profile.release){pending=null;return old}
            val candidate=pending
            pending=target
            if(candidate==null || candidate.distance(target)>profile.release)return old
            moving=true;pending=null
        }
        if(distance<=profile.lock){moving=false;return old}
        val tau=if(distance>.12) .09 else .16
        val alpha=1.0-exp(-(now-last)/1000.0/tau)
        val output=old*(1-alpha)+target*alpha
        previous=output
        return output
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
