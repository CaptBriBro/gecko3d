import sys,json,contextlib,io,traceback
from .bpy_bridge import Bridge
from .model import validate
class LimitedLog(io.StringIO):
 def write(self,s):
  if self.tell()<24000:return super().write(s[:24000-self.tell()])
  return len(s)
try:
 request=json.load(sys.stdin);b=Bridge(validate(request['objects']),request.get('selected',''),request.get('project'));scope=b.install();log=LimitedLog()
 with contextlib.redirect_stdout(log),contextlib.redirect_stderr(log):exec(compile(request['script'],'<CAD Python>','exec'),scope,scope)
 result=b.export();validate(result['objects']);result['log']=log.getvalue();print(json.dumps(result,allow_nan=False))
except Exception:print(json.dumps({'error':traceback.format_exc(limit=5)}))
