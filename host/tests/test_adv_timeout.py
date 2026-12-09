import os, sys, types
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from nx2esp.esp32_client import Esp32Error
from nx2esp.radio_backend import Esp32RadioBackend

class FakeClient:
    def __init__(self): self.callbacks={}; self.adv_calls=0; self.fail=True
    def on(self,e,cb): self.callbacks[e]=cb
    def set_advertisement(self,frame,interval_ms=100):
        self.adv_calls+=1
        if self.fail: raise Esp32Error("command 0x04 timed out")
    def stop_advertisement(self): raise Esp32Error("timeout")
    def ap_stop(self): raise Esp32Error("timeout")
    def eth_tx(self,f): raise Esp32Error("timeout")

def fake_ldn():
    ldn=types.SimpleNamespace(ACCEPT_ALL=0,PLATFORM_OUNCE=1,SECURITY_MODE_PROD=1,QLAUNCH_LOCAL_COMM_ID=1,LCS_SCENE_ID=1)
    class KD:
        def __init__(self,s): pass
        def derive_data_key(self,a,b): return b"\x00"*16
    class PI:
        def __init__(self,**kw): self.connected=kw.get("connected",False)
    ldn.LdnKeyDerivation=KD; ldn.ParticipantInfo=PI
    ldn.encode_advertisement_info_v1=lambda **kw: b"\x00"*0x500
    ldn.encode_advertisement_action=lambda kd,**kw: b"body"
    ldn.build_action_frame=lambda mac,body,seq: b"frame"
    return ldn

def make():
    c=FakeClient(); left=[]
    b=Esp32RadioBackend(client=c,ldn=fake_ldn(),channel=1,
        secrets_obj=types.SimpleNamespace(lcs_passphrase=b"\x00"*16),
        application_data=b"\x00"*256,on_station_left=left.append)
    b._started=True
    return c,b,left

def test_adv_timeout_does_not_crash_and_retries_once():
    c,b,_=make(); b._send_advertisement(); assert c.adv_calls==2

def test_remove_station_survives_adv_timeout():
    c,b,left=make(); mac=b"\x02\x00\x00\x00\x00\x01"
    b.stations_by_mac[mac]=1; b._remove_station(mac)
    assert left==[mac] and mac not in b.stations_by_mac

def test_stop_survives_timeouts():
    c,b,_=make(); b.stop(); assert not b._started

if __name__=="__main__":
    test_adv_timeout_does_not_crash_and_retries_once()
    test_remove_station_survives_adv_timeout()
    test_stop_survives_timeouts()
    print("PASS")
