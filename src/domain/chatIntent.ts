/** The explicit preview button always bypasses this automatic routing. */
export function wantsChart(question:string, previous:boolean){
 const text=question.trim();
 if(/^(换成|改成|改为|只看|再加|加上|加入|取消筛选|清除条件)/.test(text)&&previous)return true;
 if(/不要画|不用画|无需画|什么是|是什么|怎么读|怎么看|如何读|如何绘制|怎么画|为什么|解释|解读|含义|区别|优缺点|适合|原理/.test(text))return false;
 return /折线图|柱状图|生成图表|画图|画一张/.test(text);
}
