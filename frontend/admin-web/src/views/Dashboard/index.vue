<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import * as echarts from 'echarts'
import { fetchDashboard } from '@/api/admin'
import type { DashboardData } from '@hw/shared/types'
import { errorMessage } from '@hw/shared/utils'

const router = useRouter()
const data = ref<DashboardData | null>(null)
const loading = ref(true)
const error = ref('')
const chartRef = ref<HTMLDivElement>()
let chart: echarts.ECharts | null = null

const channelLabels: Record<string, string> = {
  taobao: '淘宝',
  douyin: '抖音',
  xiaohongshu: '小红书',
  manual: '其他渠道'
}

const integrationLabels: Record<string, string> = {
  taobao: '淘宝订单',
  douyin: '抖音订单',
  xiaohongshu: '小红书订单',
  tencent_vod: '云视频'
}

const kpis = computed(() => [
  {
    label: '课程总数',
    value: data.value?.courses ?? 0,
    hint: '含草稿、已发布与已归档',
    tone: 'primary'
  },
  {
    label: '订单总数',
    value: data.value?.orders ?? 0,
    hint: '人工录入与历史演示订单',
    tone: 'indigo'
  },
  {
    label: '有效学习权限',
    value: data.value?.active_entitlements ?? 0,
    hint: '当前可正常学习的权益',
    tone: 'amber'
  },
  {
    label: '未使用兑换码',
    value: data.value?.unused_codes ?? 0,
    hint: '仍在有效期内、尚未兑换',
    tone: 'slate'
  }
])

const channelRows = computed(() => data.value?.channel_orders || [])
const hasChannelRows = computed(() => channelRows.value.some((row) => row.count > 0))

const integrations = computed(() =>
  Object.entries(data.value?.integrations || {}).map(([key, status]) => ({
    key,
    label: integrationLabels[key] || key,
    status,
    statusText: status === 'manual' ? '人工核验' : status === 'not_connected' ? '未连接' : status
  }))
)

const quickLinks = [
  { label: '订单核验与发码', description: '录入订单、核验付款、发码与退款', path: '/trade/orders' },
  { label: '课程与课时', description: '建课、配置课时、发布前检查', path: '/content/courses' },
  { label: '兑换码管理', description: '查看状态、作废未使用码', path: '/trade/redeem-codes' },
  { label: '学习权限', description: '按学员、课程或订单查询与撤权', path: '/users/entitlements' }
]

function renderChart() {
  nextTick(() => {
    if (!chartRef.value || !hasChannelRows.value) return
    chart?.dispose()
    chart = echarts.init(chartRef.value)
    chart.setOption({
      grid: { left: 4, right: 12, top: 20, bottom: 4, containLabel: true },
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      xAxis: {
        type: 'category',
        data: channelRows.value.map((row) => channelLabels[row.channel] || row.channel),
        axisLine: { lineStyle: { color: '#d2d2d7' } },
        axisTick: { show: false },
        axisLabel: { color: '#6e6e73', fontSize: 11 }
      },
      yAxis: {
        type: 'value',
        minInterval: 1,
        splitLine: { lineStyle: { color: '#f5f5f7' } },
        axisLabel: { color: '#86868b', fontSize: 10 }
      },
      series: [
        {
          type: 'bar',
          barWidth: 28,
          data: channelRows.value.map((row) => row.count),
          itemStyle: { color: '#0071e3', borderRadius: [7, 7, 0, 0] },
          emphasis: { itemStyle: { color: '#0071e3' } }
        }
      ]
    })
  })
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await fetchDashboard()
    renderChart()
  } catch (err) {
    error.value = errorMessage(err, '看板数据加载失败')
  } finally {
    loading.value = false
  }
}

function resize() {
  chart?.resize()
}

onMounted(() => {
  load()
  window.addEventListener('resize', resize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', resize)
  chart?.dispose()
})
</script>

<template>
  <div class="dashboard admin-page">
    <div class="admin-page__head">
      <div class="admin-page__title">
        <h1>数据看板</h1>
        <p>课程、订单、兑换码与学习权限的当前概览。所有数据来自真实接口。</p>
      </div>
      <el-button :loading="loading" @click="load">刷新数据</el-button>
    </div>

    <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" class="dashboard__alert" />

    <div class="stat-grid">
      <article v-for="kpi in kpis" :key="kpi.label" class="stat-card" :class="`stat-card--${kpi.tone}`">
        <span class="stat-card__label">{{ kpi.label }}</span>
        <strong class="stat-card__value">{{ kpi.value }}</strong>
        <span class="stat-card__hint">{{ kpi.hint }}</span>
      </article>
    </div>

    <div class="dashboard__grid">
      <section class="admin-panel dashboard__chart-panel">
        <div class="dashboard__panel-head">
          <div>
            <h2>渠道订单分布</h2>
            <p>按内部店铺渠道统计的订单数量</p>
          </div>
          <el-tag size="small" effect="plain">人工模式</el-tag>
        </div>
        <div v-if="loading" class="dashboard__chart-placeholder">正在加载…</div>
        <div v-else-if="hasChannelRows" ref="chartRef" class="dashboard__chart"></div>
        <el-empty v-else description="还没有渠道订单数据" :image-size="72" />
      </section>

      <section class="admin-panel">
        <div class="dashboard__panel-head">
          <div>
            <h2>集成状态</h2>
            <p>本期仅接入本地私有视频与人工核单</p>
          </div>
        </div>
        <ul class="integration-list">
          <li v-for="item in integrations" :key="item.key">
            <div>
              <strong>{{ item.label }}</strong>
              <small>{{ item.key }}</small>
            </div>
            <el-tag :type="item.status === 'manual' ? 'warning' : 'info'" effect="plain" size="small">
              {{ item.statusText }}
            </el-tag>
          </li>
        </ul>
        <p class="integration-note">
          云视频、电商平台自动对接尚未配置，不会显示为“已连接”。订单与交付继续走人工核验。
        </p>
      </section>
    </div>

    <section class="admin-panel dashboard__quick">
      <div class="dashboard__panel-head">
        <div>
          <h2>快捷入口</h2>
          <p>按角色显示可进入的业务模块</p>
        </div>
      </div>
      <div class="quick-grid">
        <button v-for="link in quickLinks" :key="link.path" type="button" class="quick-card" @click="router.push(link.path)">
          <strong>{{ link.label }}</strong>
          <span>{{ link.description }}</span>
          <small>进入模块 →</small>
        </button>
      </div>
    </section>
  </div>
</template>

<style scoped>
.dashboard__alert {
  margin-bottom: 16px;
}

.stat-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 16px;
}

.stat-card {
  position: relative;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 18px 20px;
  border: 1px solid #d2d2d7;
  border-radius: 12px;
  background: #fff;
  box-shadow: 0 1px 2px rgba(29, 29, 31, 0.03);
}

.stat-card::after {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  width: 3px;
  height: 100%;
  background: #0071e3;
}

.stat-card--indigo::after {
  background: #5e5ce6;
}

.stat-card--amber::after {
  background: #0071e3;
}

.stat-card--slate::after {
  background: #86868b;
}

.stat-card__label {
  color: #6e6e73;
  font-size: 12px;
}

.stat-card__value {
  color: #1d1d1f;
  font-size: 30px;
  font-weight: 700;
  line-height: 1.15;
  letter-spacing: -0.03em;
}

.stat-card__hint {
  color: #86868b;
  font-size: 10px;
  line-height: 1.5;
}

.dashboard__grid {
  display: grid;
  grid-template-columns: minmax(0, 1.45fr) minmax(0, 0.75fr);
  gap: 16px;
  margin-bottom: 16px;
}

.dashboard__panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
}

.dashboard__panel-head h2 {
  margin: 0;
  color: #1d1d1f;
  font-size: 15px;
  font-weight: 650;
}

.dashboard__panel-head p {
  margin: 4px 0 0;
  color: #86868b;
  font-size: 10px;
}

.dashboard__chart {
  height: 260px;
}

.dashboard__chart-placeholder {
  display: grid;
  height: 260px;
  place-items: center;
  color: #86868b;
  font-size: 12px;
}

.integration-list {
  display: grid;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.integration-list li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 12px;
  border-radius: 9px;
  background: #f5f5f7;
}

.integration-list li div {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.integration-list strong {
  color: #1d1d1f;
  font-size: 12px;
  font-weight: 600;
}

.integration-list small {
  color: #86868b;
  font-size: 9px;
  letter-spacing: 0.04em;
}

.integration-note {
  margin: 14px 0 0;
  padding-top: 12px;
  border-top: 1px solid #f5f5f7;
  color: #86868b;
  font-size: 10px;
  line-height: 1.7;
}

.quick-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.quick-card {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 5px;
  padding: 16px;
  border: 1px solid #d2d2d7;
  border-radius: 11px;
  background: #f5f5f7;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.16s ease, background 0.16s ease;
}

.quick-card:hover {
  border-color: #cce4ff;
  background: #f5f5f7;
}

.quick-card strong {
  color: #1d1d1f;
  font-size: 13px;
  font-weight: 600;
}

.quick-card span {
  color: #6e6e73;
  font-size: 10px;
  line-height: 1.6;
}

.quick-card small {
  margin-top: 4px;
  color: #0071e3;
  font-size: 10px;
}
</style>
