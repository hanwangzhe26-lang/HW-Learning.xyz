(function(){
  var timer=setTimeout(function(){show('页面加载较慢，请检查网络，或点击下方重新加载。')},15000);
  function show(message){var node=document.getElementById('startup-message');if(node)node.textContent=message;else clearTimeout(timer)}
  window.addEventListener('error',function(event){var node=event.target;if(node&&node.tagName==='SCRIPT'&&node.src.indexOf('/assets/')!==-1)show('页面资源加载失败，请检查网络后重新加载。')},true);
})();
