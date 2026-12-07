package br.com.eyemouse

/** One explicit mode at a time: no competition between automatic actions. */
enum class ControlMode { CURSOR, DWELL, BLINK, SCROLL }
enum class Command { NONE, TAP, SCROLL_UP, SCROLL_DOWN }
enum class EyeState { OPEN, CLOSED, TRANSITION, UNKNOWN }
data class ControlOutput(val point:P?, val progress:Double=0.0, val command:Command=Command.NONE)

/** Conservative bilateral closure followed by stable reopening; never click on a missing frame. */
class GestureEngine(private val mode:ControlMode, dwellMs:Long=1000, stability:StabilityProfile=StabilityProfile.STABLE) {
    private val dwell=DwellEngine(dwellMs)
    private val cursor=AdaptiveCursor(stability)
    private var last:Long?=null
    private var stable:P?=null
    private var stableSince=0L
    private var closedSince:Long?=null
    private var reopenSince:Long?=null
    private var candidate:P?=null
    private var cooldownUntil=0L
    private var edge=0
    private var edgeSince=0L
    private var edgeLatched=false
    private var transitionSince:Long?=null
    private var centerSince:Long?=null
    fun interrupt(){
        dwell.reset();cursor.reset();last=null;stable=null;closedSince=null;reopenSince=null;candidate=null;edge=0;transitionSince=null;centerSince=null
        // Preserve scroll rearm and cooldown on tracking loss.
    }
    fun update(raw:P?, eyes:EyeState, now:Long, valid:Boolean=true):ControlOutput {
        if(!valid || eyes==EyeState.UNKNOWN || (eyes==EyeState.OPEN && (raw==null || !raw.finite() || raw.x !in -.20..1.20 || raw.y !in -.20..1.20))){interrupt();return ControlOutput(null)}
        if(last?.let{now<=it || now-it>250}==true)interrupt()
        last=now
        if(eyes==EyeState.TRANSITION){
            dwell.reset();edge=0;centerSince=null
            if(mode!=ControlMode.BLINK){interrupt();return ControlOutput(null)}
            if(transitionSince==null)transitionSince=now
            if(now-transitionSince!!>160){interrupt();return ControlOutput(null)}
            return ControlOutput(candidate)
        }
        if(transitionSince?.let{now-it>160}==true)interrupt()
        transitionSince=null
        if(eyes==EyeState.CLOSED){
            dwell.reset();edge=0;centerSince=null
            if(mode!=ControlMode.BLINK){stable=null;return ControlOutput(null)}
            if(reopenSince!=null){candidate=null;reopenSince=null;closedSince=now;stable=null}
            if(closedSince==null){
                closedSince=now
                candidate=stable?.takeIf{now>=cooldownUntil && now-stableSince>=400}
            }
            if(now-closedSince!!>1000)candidate=null
            return ControlOutput(candidate)
        }
        if(mode==ControlMode.CURSOR)return ControlOutput(cursor.update(raw!!,now))
        val point=dwell.update(raw!!,now,mode==ControlMode.DWELL)?:return ControlOutput(null)
        if(mode==ControlMode.DWELL)return ControlOutput(point.p,point.progress,if(point.click)Command.TAP else Command.NONE)
        if(mode==ControlMode.BLINK){
            if(closedSince!=null){
                val duration=now-closedSince!!;closedSince=null
                if(duration !in 450L..1000L || candidate?.distance(point.p)?.let{it>.045}!=false)candidate=null
                reopenSince=if(candidate!=null)now else null;stable=null
            }
            if(reopenSince!=null){
                val target=candidate
                if(target==null || target.distance(point.p)>.045){candidate=null;reopenSince=null}
                else if(now-reopenSince!!>=180){
                    candidate=null;reopenSince=null;cooldownUntil=now+1500;stable=null
                    return ControlOutput(target,1.0,Command.TAP)
                }else return ControlOutput(target,(now-reopenSince!!)/180.0)
            }
            if(stable?.distance(point.p)?.let{it<=.035}!=true){stable=point.p;stableSince=now}
        }
        if(mode==ControlMode.SCROLL){
            val p=point.p
            val zone=if(p.x in .25.. .75 && p.y<=.16)-1 else if(p.x in .25.. .75 && p.y>=.84)1 else 0
            if(p.y in .30.. .70){
                if(centerSince==null)centerSince=now
                if(now-centerSince!!>=300)edgeLatched=false
            }else centerSince=null
            if(zone==0 || edgeLatched || now<cooldownUntil){edge=0;return ControlOutput(p)}
            if(zone!=edge){edge=zone;edgeSince=now}
            val progress=((now-edgeSince)/1200.0).coerceIn(0.0,1.0)
            if(progress>=1){edgeLatched=true;cooldownUntil=now+1200;edge=0;return ControlOutput(p,1.0,if(zone<0)Command.SCROLL_UP else Command.SCROLL_DOWN)}
            return ControlOutput(p,progress)
        }
        return ControlOutput(point.p)
    }
}
