// This entry point belongs only in the local, opt-in lesson preview.
export const guard=Object.freeze({"lesson":"mma_01_stance","lessonVersion":1,"modelVersion":3,"clip":"ROKAN_MMA_Guard_7_v1","clipVersion":1,"steps":[[0,"گارد پایه با پای چپ جلو"],[2,"پای راست را عقب بگذار"],[5,"زانوها کمی خم، وزن روی هر دو پا"],[8,"دست چپ جلو، مشت راست کنار گونه"],[11,"چانه پایین، آرنج‌ها نزدیک دنده‌ها"],[14,"اول پای جلو، بعد پای عقب"],[17,"با پای عقب برگرد و گارد را نگه دار"]],"fit":"guard-private-1","bytes":42777624,"sha256":"8c41e7ee89bbfe3a4399916ba6612d7dab5f7ac5301d0330b59c9cb719e72a51","rig":"ROKAN_Rig_18_v1"});
export async function guardDocument({lesson,lessonVersion,modelVersion,clip,clipVersion,coach,signal}) {
  const url=new URL("./index.html",import.meta.url);
  if(!["localhost","127.0.0.1","[::1]","forotanihamed-maker.github.io"].includes(url.hostname)||url.origin!==location.origin)
    throw Error("نمایش سه‌بعدی فقط در پیش‌نمایش خصوصی فعال است.");
  if(lesson!==guard.lesson || lessonVersion!==guard.lessonVersion ||
    modelVersion!==guard.modelVersion || clip!==guard.clip || clipVersion!==guard.clipVersion ||
    !["man","woman"].includes(coach))
    throw Error("شناسه یا نسخهٔ درس و مربی سازگار نیست.");
  const timeout=AbortSignal.timeout(90000);
  const buffers=[];
  for(const part of ["part-00","part-01","part-02","part-03","part-04","part-05","part-06","part-07","part-08","part-09","part-10","part-11","part-12","part-13","part-14","part-15","part-16","part-17","part-18","part-19","part-20","part-21","part-22","part-23","part-24","part-25","part-26","part-27"]){
    const response=await fetch(new URL(part,import.meta.url),{cache:"no-store",credentials:"omit",redirect:"error",
      signal:signal?AbortSignal.any([signal,timeout]):timeout});
    if(!response.ok)throw Error("بستهٔ خصوصی گارد بارگیری نشد.");
    buffers.push(new Uint8Array(await response.arrayBuffer()));
  }
  const data=new Uint8Array(buffers.reduce((total,buffer)=>total+buffer.length,0));
  let offset=0;
  for(const buffer of buffers){data.set(buffer,offset);offset+=buffer.length;}

  const hash=await crypto.subtle.digest("SHA-256",data);
  const hex=Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,"0")).join("");
  if(guard.bytes!==data.byteLength || hex!==guard.sha256)throw Error("بستهٔ گارد با نسخهٔ تحویل تطبیق ندارد.");
  const html=new TextDecoder().decode(data);
  const start='let sex="man",mode="lesson"';
  if(html.split(start).length!==2)throw Error("ورودی مربی شناخته نشد.");
  return html.replace(start,'let sex="'+coach+'",mode="lesson"');
}
