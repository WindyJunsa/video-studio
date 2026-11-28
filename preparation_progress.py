"""Measured, stage-specific progress. Unknown work never gets a fake percentage."""
import json,math,time
PREFIX='@@preparation-progress:'

def report(log,stage,label,completed=None,total=None,unit='',eta=None):
    log(PREFIX+json.dumps({'stage':stage,'label':label,'completed':completed,'total':total,'unit':unit,'etaSeconds':eta}))

class ProgressTracker:
    def __init__(self,clock=time.monotonic,wall=time.time):
        self.clock=clock;self.wall=wall;self.started=clock();self.stage=None;self.stage_started=self.started
    def update(self,event):
        now=self.clock()
        if event['stage']!=self.stage:self.stage=event['stage'];self.stage_started=now
        done=event.get('completed');total=event.get('total');elapsed=max(0,now-self.stage_started)
        numeric=lambda x:isinstance(x,(int,float)) and math.isfinite(x)
        measured=numeric(done) and numeric(total) and total>0
        fraction=min(1,max(0,done/total)) if measured else None
        eta=event.get('etaSeconds')
        if not numeric(eta) or eta<0:eta=None
        if measured and fraction==1:eta=0
        elif eta is None and measured and done>0 and elapsed>=3:eta=elapsed*(total-done)/done
        return {**event,'state':'running','percent':round(fraction*100,1) if fraction is not None else None,
                'etaSeconds':max(0,eta) if eta is not None else None,'stageElapsed':round(elapsed),
                'elapsed':round(now-self.started),'updatedAt':self.wall()}
