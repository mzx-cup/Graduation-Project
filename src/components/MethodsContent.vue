<script setup lang="ts">
import { ArrowRight, Layers } from "lucide-vue-next";
</script>
<template>
      <section class="research-cover glass">
        <div>
          <span class="eyebrow">GRADUATION RESEARCH · 2026</span>
          <h2>
            大数据背景下中国四大直辖市<br />城乡居民收入与消费数据分析与可视化
          </h2>
          <p>重庆 · 北京 · 上海 · 天津</p>
          <div class="research-tags">
            <span>任务书研究期 2013—2025</span><span>Spark · SQL · FastAPI</span
            ><span>官方统计数据</span>
          </div>
        </div>
        <div class="research-graphic">
          <Layers :size="80" :stroke-width="0.6" /><span
            >4 CITIES<br />13 YEARS</span
          >
        </div>
      </section>
      <div class="method-grid">
        <section class="glass method-card">
          <span class="method-number">01</span>
          <h3>数据口径与范围</h3>
          <p>
            收支金额为年度名义人均值，单位元。城镇与农村按官方常住地口径分类；不混入“全体居民”数据。全国数据仅作参照，覆盖
            2020—2024 年。
          </p>
          <p>
            指标卡默认仅在全部所选城市都有数据的年份计算简单均值。切换为首尾共有城市时，各年都使用这一固定城市集合，缺测留空。逐年可用模式按各年有记录的城市计算，首尾城市不同则不计算累计变化。各口径均不能解读为人口加权的四市居民整体水平。结构分析按所选年份展示，独立于顶部年份筛选。
          </p>
        </section>
        <section class="glass method-card">
          <span class="method-number">02</span>
          <h3>差距与消费率</h3>
          <div class="formula">城乡比 = 城镇人均值 / 农村人均值</div>
          <div class="formula">绝对差 = 城镇人均值 − 农村人均值</div>
          <div class="formula">消费率 = 人均消费 / 人均收入 × 100%</div>
          <p>
            相对差距与绝对差额需要结合解读。消费率的补数不直接等于统计意义上的储蓄率。
          </p>
        </section>
        <section class="glass method-card">
          <span class="method-number">03</span>
          <h3>相关性分析</h3>
          <div class="formula">
            r = Σ[(x − x̄)(y − ȳ)] / √[Σ(x − x̄)² Σ(y − ȳ)²]
          </div>
          <p>
            使用 Pearson 相关系数；一阶差分使用 Δxₜ = xₜ − xₜ₋₁。至少 3
            个有效观测且方差非零时计算。
          </p>
          <p>
            共同时间趋势、名义价格变化与疫情冲击都可能影响结果。相关性不能证明因果关系。
          </p>
        </section>
        <section class="glass method-card">
          <span class="method-number">04</span>
          <h3>熵权法综合评价</h3>
          <p>
            四项收入消费水平为正向指标，两项城乡比为逆向指标。熵权模型固定在四市
            2020—2025 年 24 条观测上共同 min-max 定标，筛选不会改变权重。
          </p>
          <div class="formula">
            pᵢⱼ = zᵢⱼ / Σᵢzᵢⱼ　 eⱼ = −Σᵢpᵢⱼ ln(pᵢⱼ) / ln(24)
          </div>
          <div class="formula">
            wⱼ = (1 − eⱼ) / Σⱼ(1 − eⱼ)　 Sᵢ = 100 Σⱼwⱼzᵢⱼ
          </div>
          <p>
            0 ln 0 取
            0，筛选不改变定标与权重。结果为探索性模型得分，不是官方排名。
          </p>
        </section>
        <section class="glass method-card">
          <span class="method-number">05</span>
          <h3>真实性与可复现性</h3>
          <p>
            第一版核验档案包含208个收支值、96个结构分项和48个全国参照值（含历史年份）。第二版正式期和新增数据的当前数量、核验状态见数据工程，不能将历史档案数量当作研究样本。
          </p>
          <p>
            年鉴图片由人工读取，不能宣称完全无误。原始 CSV
            保留；Python与真实Spark执行清洗，数据库保存发布快照，FastAPI提供网站数据。
          </p>
          <RouterLink to="/data" class="text-link"
            >查看数据与来源 <ArrowRight :size="13"
          /></RouterLink>
        </section>
        <section class="glass method-card">
          <span class="method-number">06</span>
          <h3>研究的边界</h3>
          <p>
            四市只是特定样本，不代表全国。2013—2025 年单城 13
            年样本适合描述性比较，复杂回归与因果推断应谨慎。
          </p>
          <p>
            本版未用全国 CPI 代替各市城乡
            CPI；未将两部门不平等指标当作居民整体基尼系数。教育、医疗等未经逐项核验的数据暂未进入网站。
          </p>
        </section>
      </div>
    </template>
