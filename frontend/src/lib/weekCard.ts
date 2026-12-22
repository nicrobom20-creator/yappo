// Generated on-device. No name, photo, referral code or account ID.
export async function weekCard(days:number, lessons:number) {
  const canvas = document.createElement("canvas");
  canvas.width=900;
  canvas.height=1200;
  const ctx=canvas.getContext("2d");
  if (!ctx) throw new Error("canvas");
  const art=new Image();
  art.src="/journey/night.webp";
  await Promise.all([art.decode(),document.fonts.ready]);
  const scale=Math.max(canvas.width/art.width,canvas.height/art.height);
  ctx.drawImage(art,(canvas.width-art.width*scale)/2,0,art.width*scale,art.height*scale);
  const tint=ctx.createLinearGradient(0,0,0,1200);
  tint.addColorStop(0,"#080f2bbd");
  tint.addColorStop(.46,"#10143938");
  tint.addColorStop(.79,"#0a122eee");
  ctx.fillStyle=tint;
  ctx.fillRect(0,0,900,1200);
  ctx.textAlign="center";
  const label = (text:string,y:number,size:number,color:string) => {
    ctx.fillStyle=color;
    ctx.font="750 "+size+"px Onest, sans-serif";
    ctx.fillText(text,450,y,810);
  }
  label("Yappo",120,69,"#8af9bd");
  label("Моя неделя",232,83,"white");
  label("Дней занятий",740,50,"#ffe09a");
  label(days+" из 7",892,147,"white");
  label("Новых этапов — "+lessons,988,48,"white");
  label("@YappoLang_Bot",1120,41,"#8af9bd");
  return new Promise<File>((resolve,reject)=>canvas.toBlob(blob=>{
    if (blob) resolve(new File([blob],"yappo-week.png",{type:"image/png"}));
    else reject(new Error("card"));
  },"image/png"));
}
