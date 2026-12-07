package br.com.eyemouse

fun main(){
    var count=0
    fun test(name:String,block:()->Unit){block();count++;println("PASS $name")}
    val targets=listOf(P(.5,.5),P(.15,.18),P(.85,.18),P(.85,.82),P(.15,.82))
    test("affine mapping recovers synthetic coordinates"){
        val c=Calibration.fit(targets.map{P((it.x-.4)/5,(it.y-.3)/8) to it})!!
        check(c.map(P(.04,.05)).distance(P(.6,.7))<1e-7)
    }
    test("reject constant gaze"){check(Calibration.fit(targets.map{P(.01,.01) to it})==null)}
    test("reject nonfinite input"){check(Calibration.fit(targets.map{P(Double.NaN,.1) to it})==null)}
    test("dwell fires once, after 1 s, requires movement to rearm"){
        val d=DwellEngine();val p=P(.5,.5)
        for(t in 100L..1000L step 100)check(!d.update(p,t,true)!!.click)
        check(d.update(p,1100,true)!!.click)
        for(t in 1200L..3000L step 100)check(!d.update(p,t,true)!!.click)
        for(t in 3100L..4000L step 100)d.update(P(.85,.85),t,true)
        var count=0;for(t in 4100L..5500L step 100)if(d.update(P(.85,.85),t,true)!!.click)count++
        check(count==1)
    }
    test("disabled clicks never fire"){val d=DwellEngine();for(t in 100L..3000L step 100)check(!d.update(P(.5,.5),t,false)!!.click)}
    test("tracking gaps reset dwell"){val d=DwellEngine();for(t in 100L..800L step 100)d.update(P(.5,.5),t,true);check(!d.update(P(.5,.5),1500,true)!!.click);check(d.update(P(.5,.5),1600,true)!!.progress<.2)}
    test("cursor clamps to display"){val p=DwellEngine().update(P(-1.0,2.0),100,true)!!.p;check(p==P(0.0,1.0))}
    test("missing and closed eye landmarks rejected"){
        check(EyeFeatures.extract(emptyList())==null)
        val l=MutableList(478){P(.5,.5)};check(EyeFeatures.extract(l)==null)
        fun eye(a:Int,b:Int,top:Int,bottom:Int,iris:Int,x:Double){l[a]=P(x,.5);l[b]=P(x+.1,.5);l[top]=P(x+.05,.48);l[bottom]=P(x+.05,.52);l[iris]=P(x+.06,.505)}
        eye(33,133,159,145,468,.2);eye(362,263,386,374,473,.6)
        check(EyeFeatures.extract(l)!!.distance(P(.1,.05))<1e-6)
        l[145]=l[159];check(EyeFeatures.extract(l)==null)
    }
    test("tracking reset preserves anti-repeat guard"){
        val d=DwellEngine();for(t in 100L..1100L step 100)d.update(P(.5,.5),t,true);d.reset();for(t in 2000L..4000L step 100)check(!d.update(P(.5,.5),t,true)!!.click)
    }
    val pose=FacePose(P(.5,.4),.25,0.0,P(0.0,.3))
    fun observation(t:P,offset:P=P(0.0,0.0))=Observation(P((t.x-.4)/5,(t.y-.3)/8)+offset,pose)
    fun advance(c:CalibrationSession,t:P,start:Long,offset:P=P(0.0,0.0)){
        for(dt in 0L..1800L step 100)c.observe(observation(t,offset),start+dt)
    }
    test("nine training targets alone cannot activate control"){
        val c=CalibrationSession();CalibrationSession.training.forEachIndexed{i,t->advance(c,t,100L+2000L*i)}
        check(c.model!=null && !c.ready && c.index==9 && c.failure==null)
    }
    test("independent targets pass for consistent synthetic gaze"){
        val c=CalibrationSession();CalibrationSession.targets.forEachIndexed{i,t->advance(c,t,100L+2000L*i)}
        check(c.ready && c.quality!!.rms<1e-7 && c.target==null)
    }
    test("bad holdout prevents activation"){
        val c=CalibrationSession();CalibrationSession.targets.forEachIndexed{i,t->advance(c,t,100L+2000L*i,if(i>=9)P(.06,.04) else P(0.0,0.0))}
        check(!c.ready && c.failure!=null && c.quality?.accepted==false)
    }
    test("constant gaze rejected without target overflow"){
        val c=CalibrationSession();CalibrationSession.training.forEachIndexed{i,_->advance(c,P(.5,.5),100L+2000L*i)}
        check(c.failure!=null && !c.ready);c.observe(null,22000L);check(!c.ready)
    }
    test("pose guard accepts small changes and rejects translation scale roll yaw proxy"){
        check(pose.compatible(pose.copy(center=P(.51,.41),width=.26,roll=.05)))
        check(!pose.compatible(pose.copy(center=P(.56,.4))))
        check(!pose.compatible(pose.copy(width=.35)))
        check(!pose.compatible(pose.copy(roll=.3)))
        check(!pose.compatible(pose.copy(nose=P(.2,.3))))
    }
    test("calibration rejects pose movement and starts sampling again"){
        val c=CalibrationSession();val o=observation(P(.5,.5));c.observe(o,100L)
        for(t in 200L..2000L step 100)c.observe(o.copy(pose=pose.copy(center=P(.8,.4))),t)
        check(c.index==0);advance(c,P(.5,.5),2100L);check(c.index==1)
    }
    test("unstable gaze does not advance calibration"){
        val c=CalibrationSession();for(t in 100L..1900L step 100)c.observe(observation(P(.5,.5),P(if(t%200L==0L).05 else -.05,0.0)),t)
        check(c.index==0 && !c.ready)
    }
    test("tracking interruption restarts target timer"){
        val c=CalibrationSession();val o=observation(P(.5,.5));for(t in 100L..1400L step 100)c.observe(o,t);c.observe(null,1500L)
        for(t in 1600L..2400L step 100)c.observe(o,t);check(c.index==0)
    }
    val center=P(.5,.5)
    fun open(e:GestureEngine,from:Long,to:Long,p:P=center):List<ControlOutput> = (from..to step 100).map{e.update(p,EyeState.OPEN,it)}
    fun close(e:GestureEngine,from:Long,to:Long)=(from..to step 100).map{e.update(null,EyeState.CLOSED,it)}
    test("cursor mode never dispatches actions"){
        val e=GestureEngine(ControlMode.CURSOR);check(open(e,100,4000).all{it.command==Command.NONE});check(close(e,4100,4700).all{it.command==Command.NONE})
    }
    test("natural blink cannot click"){
        val e=GestureEngine(ControlMode.BLINK);open(e,100,600);close(e,700,800);check(open(e,900,1300).all{it.command==Command.NONE})
    }
    test("intentional closure clicks only after stable reopening"){
        val e=GestureEngine(ControlMode.BLINK);open(e,100,600);check(close(e,700,1200).all{it.command==Command.NONE});val out=open(e,1300,1800);check(out.count{it.command==Command.TAP}==1);check(out[2].command==Command.TAP)
    }
    test("blink requires stable gaze before closing"){
        val e=GestureEngine(ControlMode.BLINK);open(e,100,200);close(e,300,800);check(open(e,900,1500).none{it.command==Command.TAP})
    }
    test("overlong closure never clicks"){
        val e=GestureEngine(ControlMode.BLINK);open(e,100,600);close(e,700,2000);check(open(e,2100,2600).none{it.command==Command.TAP})
    }
    test("missing frame cancels blink candidate"){
        val e=GestureEngine(ControlMode.BLINK);open(e,100,600);close(e,700,900);e.update(null,EyeState.UNKNOWN,1000);close(e,1100,1300);check(open(e,1400,1900).none{it.command==Command.TAP})
    }
    test("blink target change cancels click"){
        val e=GestureEngine(ControlMode.BLINK);open(e,100,600);close(e,700,1200);check(open(e,1300,1800,P(.9,.9)).none{it.command==Command.TAP})
    }
    test("tracking timestamp gap cancels blink"){
        val e=GestureEngine(ControlMode.BLINK);open(e,100,600);close(e,700,1000);check(open(e,1500,2000).none{it.command==Command.TAP})
    }
    test("blink cooldown prevents rapid repetition"){
        val e=GestureEngine(ControlMode.BLINK);open(e,100,600);close(e,700,1200);check(open(e,1300,2100).count{it.command==Command.TAP}==1);close(e,2200,2700);check(open(e,2800,3300).none{it.command==Command.TAP})
    }
    test("scroll requires edge fixation and center rearm"){
        val e=GestureEngine(ControlMode.SCROLL);val bottom=P(.5,.95);val top=P(.5,.05)
        check(open(e,100,1200,bottom).none{it.command!=Command.NONE});check(e.update(bottom,EyeState.OPEN,1300).command==Command.SCROLL_DOWN)
        check(open(e,1400,4000,bottom).all{it.command==Command.NONE});open(e,4100,4900);check(open(e,5000,7500,top).count{it.command==Command.SCROLL_UP}==1)
    }
    test("scroll never clicks and side edge does not scroll"){
        val e=GestureEngine(ControlMode.SCROLL);check(open(e,100,4000,P(.05,.95)).all{it.command==Command.NONE})
    }
    test("scroll tracking loss cancels progress and preserves latch"){
        val e=GestureEngine(ControlMode.SCROLL);val bottom=P(.5,.95);open(e,100,1000,bottom);e.interrupt();check(open(e,1100,2200,bottom).none{it.command!=Command.NONE});check(e.update(bottom,EyeState.OPEN,2300).command==Command.SCROLL_DOWN);e.interrupt();check(open(e,2400,5000,bottom).none{it.command!=Command.NONE})
    }
    test("custom dwell duration"){
        val e=GestureEngine(ControlMode.DWELL,2000);check(open(e,100,2000).none{it.command==Command.TAP});check(e.update(center,EyeState.OPEN,2100).command==Command.TAP)
    }
    test("invalid pose cancels pending command"){
        val e=GestureEngine(ControlMode.BLINK);open(e,100,600);close(e,700,1000);e.update(null,EyeState.CLOSED,1100,false);close(e,1200,1300);check(open(e,1400,1900).none{it.command==Command.TAP})
    }
    test("extreme extrapolation never triggers edge gestures"){
        val e=GestureEngine(ControlMode.SCROLL);check(open(e,100,4000,P(.5,2.0)).all{it.point==null && it.command==Command.NONE})
    }
    test("short bilateral transition preserves valid blink"){
        val e=GestureEngine(ControlMode.BLINK);open(e,100,600);e.update(null,EyeState.TRANSITION,650);close(e,700,1200);e.update(null,EyeState.TRANSITION,1250);check(open(e,1300,1800).count{it.command==Command.TAP}==1)
    }
    test("long ambiguous transition cancels blink"){
        val e=GestureEngine(ControlMode.BLINK);open(e,100,600);close(e,700,1200);e.update(null,EyeState.TRANSITION,1250);e.update(null,EyeState.TRANSITION,1450);check(open(e,1500,2000).none{it.command==Command.TAP})
    }
    test("scroll center rearm requires sustained return"){
        val e=GestureEngine(ControlMode.SCROLL);val bottom=P(.5,.95);open(e,100,1300,bottom);open(e,1400,4000,bottom);e.update(center,EyeState.OPEN,4100);check(open(e,4200,6500,bottom).none{it.command!=Command.NONE})
    }
    test("linear calibration remains preferred on linear samples"){
        val pts=CalibrationSession.training.map{P((it.x-.4)/5,(it.y-.3)/8) to it}
        check(!Calibration.fit(pts)!!.nonlinear)
    }
    test("quadratic selection improves synthetic curved mapping"){
        fun screen(p:P)=P(.5+3*p.x+8*p.x*p.x+.4*p.x*p.y,.5+3*p.y-8*p.y*p.y)
        val pts=listOf(-.1,0.0,.1).flatMap{x->listOf(-.1,0.0,.1).map{y->P(x,y)}}
        val model=Calibration.fit(pts.map{it to screen(it)})!!
        check(model.nonlinear)
        val held=P(.045,-.06)
        check(model.map(held).distance(screen(held))<.015)
    }
    test("stable cursor rejects jitter and isolated outlier"){
        val f=AdaptiveCursor();val p=P(.5,.5);f.update(p,100)
        for(i in 1..100)check(f.update(P(.5+if(i%2==0).035 else -.035,.5),100L+i*40)==p)
        check(f.update(P(.99,.99),4140)==p)
        check(f.update(p,4180)==p)
    }
    test("stable cursor follows sustained gaze shift"){
        val f=AdaptiveCursor();f.update(P(.5,.5),100)
        check(f.update(P(.9,.5),140)==P(.5,.5))
        check(f.update(P(.9,.5),180)==P(.5,.5))
        check(f.update(P(.9,.5),220).x>.5)
        var p=P(.5,.5)
        for(t in 260L..1100L step 40)p=f.update(P(.9,.5),t)
        check(p.distance(P(.9,.5))<=.025)
    }
    test("responsive profile allows smaller sustained movement"){
        val stable=AdaptiveCursor();val fast=AdaptiveCursor(StabilityProfile.RESPONSIVE)
        val p=P(.5,.5);stable.update(p,100);fast.update(p,100)
        var result=p
        for(t in 140L..900L step 40){check(stable.update(P(.53,.5),t)==p);result=fast.update(P(.53,.5),t)}
        check(result.x>.52)
    }
    test("adaptive filter resets after missing frames"){
        val f=AdaptiveCursor();f.update(P(.5,.5),100)
        check(f.update(P(.2,.2),500)==P(.2,.2))
    }
    test("gesture gate stricter than cursor gate"){
        check(CalibrationQuality(.09,.14).accepted)
        check(!CalibrationQuality(.09,.14).gesturesAllowed)
        check(CalibrationQuality(.04,.08).gesturesAllowed)
    }
    test("head recovery directions match mirrored camera"){
        val r=FacePose(P(.5,.5),.25,0.0,P(0.0,.3))
        check(HeadGuide.recovery(r,r.copy(center=P(.6,.5))).contains("direita"))
        check(HeadGuide.recovery(r,r.copy(center=P(.4,.5))).contains("esquerda"))
        check(HeadGuide.recovery(r,r.copy(center=P(.5,.6))).contains("cima"))
        check(HeadGuide.recovery(r,r.copy(center=P(.5,.4))).contains("baixo"))
        check(HeadGuide.recovery(r,r.copy(width=.17)).contains("Aproxime"))
        check(HeadGuide.recovery(r,r.copy(width=.35)).contains("Afaste"))
        check(HeadGuide.recovery(r,r)=="Posição correta")
    }
    test("initial head anchor requires continuous stable pose"){
        val p=FacePose(P(.5,.5),.25,0.0,P(0.0,.3));val a=HeadAnchor()
        for(t in 100L..700L step 100)check(a.update(p,1.33,t)==null)
        check(a.update(p,1.33,800)==p)
        a.reset();check(a.update(p,1.33,1000)==null)
        check(a.update(null,1.33,1100)==null)
        check(a.update(p,1.33,1800)==null)
    }
    test("initial guide rejects off-center and distant face"){
        val p=FacePose(P(.5,.5),.25,0.0,P(0.0,.3))
        check(HeadGuide.initial(p,1.33).isEmpty())
        check(HeadGuide.initial(p.copy(width=.08),1.33).contains("Aproxime"))
        check(HeadGuide.initial(p.copy(center=P(.1,.5)),1.33).contains("esquerda"))
    }
    test("preseeded calibration preserves initial reference during interruption"){
        val p=FacePose(P(.5,.5),.25,0.0,P(0.0,.3));val s=CalibrationSession()
        s.seedPose(p);s.observe(Observation(P(.01,.01),p.copy(center=P(.6,.5))),100)
        check(s.pose==p && s.index==0)
        s.interrupt();check(s.pose==p)
    }
    println("$count tests passed")
}
