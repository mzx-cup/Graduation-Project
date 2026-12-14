import { test } from "node:test";
import assert from "node:assert/strict";
import { summarizePanel, annualPairs, incomeEvidence } from "../src/domain/panel.ts";

const cities = ["北京", "上海"];
const row = (city, year, value) => ({
  city, year, urbanIncome: value, ruralIncome: value / 2,
  urbanConsumption: value / 2, ruralConsumption: value / 4, incomeRatio: 2,
});
const data = [row("北京", 2020, 100), row("上海", 2020, 300),
  row("北京", 2022, 150), row("上海", 2022, 350)];
const years = [2020,2021,2022];
const panel = (rows, mode = "complete", window = years) => summarizePanel(rows, cities, window, mode);

test("按所选城市×年份计算覆盖率，保留中间断点", () => {
  const p = panel(data);
  assert.deepEqual([p.actual,p.expected,p.coverage], [4,6,66.67]);
  assert.deepEqual(p.missing, [{year:2021, absent:cities}]);
  assert.deepEqual(p.kpis[0].series, [200,null,250]);
  assert.equal(p.kpis[0].growth, 25);
});
test("期初缺测不顺延，期末缺测不回填", () => {
  assert.equal(panel(data,"complete",[2019,2020,2022]).kpis[0].growth,null);
  assert.equal(panel(data,"complete",[2020,2021]).kpis[0].value,null);
});
test("逐年可用城市不能跨不同城市集合计算累计变化", () => {
  const p = panel(data.slice(1),"available");
  assert.equal(p.kpis[0].growth,null);
  assert.equal(p.ratioChange,null);
  assert.equal(panel([data[0],data[3]],"available").kpis[0].growth,null);
});
test("首尾共有样本使用相同城市，数据顺序不影响结果", () => {
  const p = panel(data.slice(1).reverse(),"paired");
  assert.equal(p.sampleLabel,"上海");
  assert.deepEqual(p.kpis[0].series,[300,null,350]);
  assert.ok(Math.abs(p.kpis[0].growth-100/6)<1e-8);
});
test("单年、零基期和无观测不显示增长率", () => {
  assert.equal(panel(data,"complete",[2020]).ratioChange,null);
  assert.equal(panel([]).kpis[0].value,null);
  assert.equal(panel([row("北京",2020,0),data[2]],"paired").kpis[0].growth,null);
});
test("差分只取相邻年份", () => {
  assert.deepEqual(annualPairs([data[2],data[0],row("北京",2023,160)],"urbanIncome","ruralIncome",true),[[10,5,2023]]);
});

test("研究发现只使用首尾都有记录的城市，并独立比较比值与差额", () => {
  const rows = data.map((r,i) => ({...r, incomeRatio: [2,3,1.9,2.5][i], incomeGap: [40,60,45,55][i]}));
  const pairs = incomeEvidence(rows,cities,2020,2022);
  assert.deepEqual(pairs.map(p=>p.opposite), [true,false]);
  assert.equal(incomeEvidence(rows,cities,2020,2020).length,0);
  assert.equal(incomeEvidence(rows.slice(1),cities,2020,2022).length,1);
});

import { matches, matrix } from "../src/domain/explorer.ts";
test("组合条件同时生效，透视空位不填零", () => {
  const conditions = [{key:"urbanIncome",op:"gte",value:150},{key:"urbanIncome",op:"lt",value:350}];
  const rows = data.filter(r=>matches(r,"北京",conditions));
  assert.deepEqual(rows,[data[2]]);
  assert.deepEqual(matrix(rows,years,"urbanIncome"),[{city:"北京",values:[null,null,150]}]);
});

import { initialCards, validCards, boardSeries, move } from "../src/domain/board.ts";
test("看板排序不修改原布局，拒绝重复卡片",()=>{
  const cards=initialCards();
  assert.ok(validCards(cards));
  assert.equal(move(cards,0,2)[2],cards[0]);
  assert.equal(validCards([cards[0],cards[0]]),false);
});
test("排名并列、缺失与斜率端点",()=>{
  const rows=["北京","天津","上海"].map((city,i)=>({city,year:2020,ruralIncome:i===2?2:3}));
  const args=[rows,rows.map(r=>r.city),[2020,2021,2022]];
  const c=initialCards()[0];
  assert.deepEqual(boardSeries({...c,kind:"rank"},...args).data.map(d=>d.data),[[1,null,null],[1,null,null],[3,null,null]]);
  assert.deepEqual(boardSeries({...c,kind:"slope"},...args).axis,[2020,2022]);
});

import {compareGrid} from "../src/domain/matrix.ts";
test("热力矩阵差值只用相邻年份，零值参与比较，负向与正向同尺度",()=>{
 const rows=[10,0,5,null,7].map((ruralIncome,i)=>({city:"上海",year:2020+i,ruralIncome}));
 const x=compareGrid(rows,["上海"],[2020,2021,2022,2023,2024],"ruralIncome","delta");
 assert.deepEqual(x.table[0].cells.map(c=>c.value),[null,-10,5,null,null]);
 assert.equal(x.shade(-10),-1);assert.equal(x.shade(5),0.5);
 assert.equal(compareGrid(rows,["上海"],[2021,2022],"ruralIncome","delta").count,1);
});
test("矩阵常量与空样本不会产生无效色阶",()=>{
 const x=compareGrid([{city:"北京",year:2020,ruralRate:0}],["北京"],[2020],"ruralRate","value");
 assert.equal(x.shade(0),0.5);
 assert.equal(compareGrid([],["北京"],[2020],"ruralRate","value").count,0);
});

import {remember} from "../src/domain/board.ts";
test("布局撤销后继续编辑会清除重做分支，最多保留30步",()=>{
 let h={frames:["a","b","c"],cursor:1};
 assert.equal(remember(h,"b"),h);
 h=remember(h,"d");
 assert.deepEqual(h,{frames:["a","b","d"],cursor:2});
 for(let i=0;i<40;i++)h=remember(h,String(i));
 assert.equal(h.frames.length,31);
 assert.equal(h.frames[h.cursor],"39");
});

import {sizeCard} from "../src/domain/board.ts";
test("网格宽高边界、旧布局兼容与非法尺寸",()=>{
 const card=initialCards()[0];
 const next=sizeCard(card,16,100);
 assert.deepEqual([next.span,next.height,next.wide],[12,320,true]);
 assert.ok(validCards([next]));
 assert.ok(validCards([card]));
 assert.equal(validCards([{...card,span:-1}]),false);
});

import {wantsChart} from "../src/domain/chatIntent.ts";
test("解释图表不会跳转到绘图，明确请求和连续修改保留预览",()=>{
 assert.equal(wantsChart("请用一句话解释什么是堆叠柱状图。",false),false);
 assert.equal(wantsChart("折线图和柱状图的区别是什么",true),false);
 assert.equal(wantsChart("画一张北京农村收入折线图",false),true);
 assert.equal(wantsChart("换成柱状图",true),true);
 assert.equal(wantsChart("只看上海",true),true);
});

import {raceFrames} from "../src/domain/board.ts";
test("排名回放共用跨年刻度，并列、负值与缺失可区分",()=>{
 const cities=["重庆","天津","北京"];
 const rows=[-10,20,20,30,0].map((incomeGap,i)=>({city:cities[i%3],year:2020+Math.floor(i/3),incomeGap}));
 const {zero,frames}=raceFrames(rows,cities,[2020,2021],"incomeGap");
 assert.equal(zero,.25);
 assert.deepEqual(frames[0].map(r=>r.rank),[1,1,3]);
 assert.deepEqual(frames[0].map(r=>r.fraction),[.5,.5,-.25]);
 assert.ok(frames[1].every(r=>r.rank===null));
 assert.deepEqual(frames[1].map(r=>r.value),[30,0,null]);
});
