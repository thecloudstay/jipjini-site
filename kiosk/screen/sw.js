// 키오스크 화면 오프라인 저장: 인터넷이 되면 항상 새 판을 받고, 끊겼을 때만 저장본을 쓴다.
var C="kiosk-v1";
self.addEventListener("install",function(){ self.skipWaiting(); });
self.addEventListener("activate",function(e){ e.waitUntil(self.clients.claim()); });
self.addEventListener("fetch",function(e){
  var r=e.request; if(r.method!=="GET") return;
  var u=new URL(r.url); if(u.origin!==location.origin) return;
  e.respondWith(
    fetch(r).then(function(res){
      if(res&&res.ok){ var c=res.clone(); caches.open(C).then(function(k){ k.put(r,c); }); }
      return res;
    }).catch(function(){
      return caches.match(r,{ignoreSearch:true}).then(function(m){ return m||Response.error(); });
    })
  );
});
