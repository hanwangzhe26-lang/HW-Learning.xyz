<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  createOrder,
  fetchAdminCourses,
  fetchMappings,
  fetchOrders,
  fetchShops,
  issueCode,
  refundOrderItem,
  verifyPayment
} from '@/api/admin'
import type { Course, Mapping, Order, OrderItem, OrderStatus, RedeemCode, Shop } from '@hw/shared/types'
import {
  ORDER_ITEM_STATUS_LABELS,
  ORDER_STATUS_LABELS,
  SHOP_CHANNEL_LABELS
} from '@hw/shared/constants'
import {
  errorMessage,
  formatDateTime,
  formatMoney,
  hasAnyRole,
  yuanToCents
} from '@hw/shared/utils'
import { useUserStore } from '@/store/modules/user'

interface OrderLine {
  external_line_id: string
  sku: string
  amountYuan: number
  courseTitle: string
}

const userStore = useUserStore()
const canOperate = computed(() => hasAnyRole(userStore.roles, ['operator']))
const orderSource = (import.meta.env.VITE_ORDER_SOURCE === 'demo' ? 'demo' : 'manual') as 'manual' | 'demo'

const rows = ref<Order[]>([])
const total = ref(0)
const page = ref(1)
const keyword = ref('')
const loading = ref(false)
const error = ref('')

const shops = ref<Shop[]>([])
const mappings = ref<Mapping[]>([])
const courses = ref<Course[]>([])

const orderVisible = ref(false)
const orderSubmitting = ref(false)
const orderForm = reactive({
  shop_id: '',
  external_order_id: '',
  items: [] as OrderLine[]
})

const codeVisible = ref(false)
const codePlaintext = ref('')
const codeNotice = ref('')
const codeCourse = ref('')

const refundVisible = ref(false)
const refundSubmitting = ref(false)
const refundForm = reactive({ itemId: '', amount: 0, external_refund_id: '', reason: '' })

const shopMappings = computed(() =>
  mappings.value.filter((mapping) => mapping.shop_id === orderForm.shop_id && mapping.status === 'active')
)

function statusType(status: OrderStatus): 'success' | 'warning' | 'danger' | 'info' {
  if (status === 'paid_verified') return 'success'
  if (status === 'partially_refunded') return 'warning'
  if (status === 'refunded') return 'danger'
  return 'info'
}

function itemStatusType(status: OrderItem['status']): 'success' | 'danger' | 'info' {
  if (status === 'paid_verified') return 'success'
  if (status === 'refunded') return 'danger'
  return 'info'
}

function courseOf(mapping: Mapping | undefined): string {
  if (!mapping) return ''
  return mapping.course_title || mapping.course_code || mapping.course_id.slice(0, 8)
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await fetchOrders({ p: page.value, q: keyword.value.trim() })
    rows.value = data.items
    total.value = data.total
  } catch (err) {
    error.value = errorMessage(err, '订单列表加载失败')
    rows.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

async function loadAllMappings(): Promise<Mapping[]> {
  const all: Mapping[] = []
  for (let p = 1; p <= 5; p += 1) {
    const data = await fetchMappings({ p })
    all.push(...data.items)
    if (all.length >= data.total) break
  }
  return all
}

async function loadOptions() {
  try {
    const [shopData, mappingData, courseData] = await Promise.all([
      fetchShops({ p: 1 }),
      loadAllMappings(),
      fetchAdminCourses({ p: 1 })
    ])
    shops.value = shopData.items.filter((shop) => shop.status === 'active')
    mappings.value = mappingData
    courses.value = courseData.items
  } catch {
    // 选项失败时保留空列表，订单列表仍可查看。
  }
}

function search() {
  page.value = 1
  load()
}

function changePage(next: number) {
  page.value = next
  load()
}

function createLine(): OrderLine {
  return { external_line_id: '', sku: '', amountYuan: 0, courseTitle: '' }
}

function openCreate() {
  orderForm.shop_id = ''
  orderForm.external_order_id = ''
  orderForm.items = [createLine()]
  orderVisible.value = true
}

function onShopChange() {
  orderForm.items.forEach((line) => {
    line.sku = ''
    line.courseTitle = ''
  })
}

function onSkuChange(line: OrderLine) {
  const mapping = shopMappings.value.find((entry) => entry.external_sku === line.sku)
  line.courseTitle = courseOf(mapping)
}

function addLine() {
  if (orderForm.items.length >= 30) {
    ElMessage.warning('单笔订单最多 30 个订单行')
    return
  }
  orderForm.items.push(createLine())
}

function removeLine(index: number) {
  if (orderForm.items.length <= 1) {
    ElMessage.warning('至少保留一个订单行')
    return
  }
  orderForm.items.splice(index, 1)
}

function validateOrder(): boolean {
  if (!orderForm.shop_id) {
    ElMessage.warning('请先选择店铺')
    return false
  }
  if (!orderForm.external_order_id.trim()) {
    ElMessage.warning('请输入外部订单号')
    return false
  }
  for (const [index, line] of orderForm.items.entries()) {
    if (!line.external_line_id.trim()) {
      ElMessage.warning(`第 ${index + 1} 行缺少明细编号`)
      return false
    }
    if (!line.sku) {
      ElMessage.warning(`第 ${index + 1} 行请选择商品 SKU`)
      return false
    }
    if (!line.amountYuan || line.amountYuan <= 0) {
      ElMessage.warning(`第 ${index + 1} 行金额需大于 0`)
      return false
    }
  }
  return true
}

async function submitOrder() {
  if (!validateOrder()) return
  orderSubmitting.value = true
  try {
    await createOrder({
      shop_id: orderForm.shop_id,
      external_order_id: orderForm.external_order_id.trim(),
      source: orderSource,
      items: orderForm.items.map((line) => ({
        external_line_id: line.external_line_id.trim(),
        sku: line.sku,
        quantity: 1,
        amount: yuanToCents(line.amountYuan)
      }))
    })
    ElMessage.success('订单已录入，待核验付款')
    orderVisible.value = false
    await load()
  } catch (err) {
    ElMessage.error(errorMessage(err, '录入订单失败'))
  } finally {
    orderSubmitting.value = false
  }
}

function mappingLabel(mapping: Mapping): string {
  return `${mapping.external_sku} · ${courseOf(mapping)}`
}

async function verify(item: OrderItem) {
  let reason = ''
  try {
    const result = await ElMessageBox.prompt(
      `核验订单行 ${item.external_line_id} 的付款。请填写核验说明（至少 2 个字）。`,
      '核验付款',
      {
        confirmButtonText: '确认核验',
        cancelButtonText: '取消',
        inputPattern: /^.{2,300}$/,
        inputErrorMessage: '说明长度需为 2–300 个字符',
        inputValue: '已核对渠道订单付款状态',
        type: 'warning'
      }
    )
    reason = String(result.value || '').trim()
  } catch {
    return
  }
  try {
    await verifyPayment(item.id, reason)
    ElMessage.success('付款已核验，可以发放兑换码')
    await load()
  } catch (err) {
    ElMessage.error(errorMessage(err, '核验付款失败'))
  }
}

async function issue(item: OrderItem) {
  let days = 30
  try {
    const result = await ElMessageBox.prompt('兑换码有效天数（1–365）', '发放兑换码', {
      confirmButtonText: '发放',
      cancelButtonText: '取消',
      inputPattern: /^\d+$/,
      inputErrorMessage: '请输入 1–365 的整数',
      inputValue: '30'
    })
    days = Math.min(365, Math.max(1, Number(result.value || 30)))
  } catch {
    return
  }
  try {
    const data: RedeemCode = await issueCode(item.id, days)
    codePlaintext.value = data.plaintext || ''
    codeNotice.value = data.notice || '兑换码明文仅展示一次，请立即安全交付。'
    codeCourse.value = data.course_title || item.course_title || ''
    codeVisible.value = true
    await load()
  } catch (err) {
    ElMessage.error(errorMessage(err, '发放兑换码失败'))
  }
}

async function copyCode() {
  try {
    await navigator.clipboard.writeText(codePlaintext.value)
    ElMessage.success('兑换码已复制')
  } catch {
    ElMessage.warning('复制失败，请手动选择兑换码文本')
  }
}

function openRefund(item: OrderItem) {
  refundForm.itemId = item.id
  refundForm.amount = item.amount
  refundForm.external_refund_id = ''
  refundForm.reason = ''
  refundVisible.value = true
}

async function submitRefund() {
  if (!refundForm.external_refund_id.trim() || refundForm.reason.trim().length < 2) {
    ElMessage.warning('请填写渠道退款编号和退款原因（原因至少 2 个字）')
    return
  }
  refundSubmitting.value = true
  try {
    await refundOrderItem(refundForm.itemId, {
      external_refund_id: refundForm.external_refund_id.trim(),
      reason: refundForm.reason.trim()
    })
    ElMessage.success('退款已登记，关联权益与未使用兑换码已撤销')
    refundVisible.value = false
    await load()
  } catch (err) {
    ElMessage.error(errorMessage(err, '登记退款失败'))
  } finally {
    refundSubmitting.value = false
  }
}

onMounted(async () => {
  await Promise.all([load(), loadOptions()])
})
</script>

<template>
  <div class="admin-page">
    <div class="admin-page__head">
      <div class="admin-page__title">
        <h1>订单管理</h1>
        <p>人工录入订单、核验付款、发放兑换码与登记退款。退款按订单行整行处理，并撤销对应权益。</p>
      </div>
      <el-button v-if="canOperate" type="primary" @click="openCreate">录入订单</el-button>
    </div>

    <div class="admin-panel">
      <div class="admin-toolbar">
        <div class="admin-toolbar__left">
          <el-input
            v-model="keyword"
            clearable
            placeholder="搜索外部订单号"
            style="width: 280px"
            @keyup.enter="search"
            @clear="search"
          />
          <el-button @click="search">搜索</el-button>
        </div>
        <div class="admin-toolbar__right">
          <el-tag size="small" :type="orderSource === 'demo' ? 'warning' : 'info'" effect="plain">
            订单来源：{{ orderSource === 'demo' ? '演示订单' : '人工录入' }}
          </el-tag>
        </div>
      </div>

      <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" style="margin-bottom: 14px" />

      <el-table v-loading="loading" :data="rows" row-key="id" stripe>
        <el-table-column type="expand">
          <template #default="{ row }">
            <div class="order-lines">
              <el-table :data="row.items || []" size="small" row-key="id">
                <el-table-column label="明细编号" width="130">
                  <template #default="{ row: item }">
                    <span class="admin-code">{{ item.external_line_id }}</span>
                  </template>
                </el-table-column>
                <el-table-column prop="sku" label="SKU" width="150" />
                <el-table-column label="课程" min-width="180">
                  <template #default="{ row: item }">{{ item.course_title || item.course_id.slice(0, 8) }}</template>
                </el-table-column>
                <el-table-column label="金额" width="110">
                  <template #default="{ row: item }">{{ formatMoney(item.amount) }}</template>
                </el-table-column>
                <el-table-column label="状态" width="110">
                  <template #default="{ row: item }">
                    <el-tag :type="itemStatusType(item.status)" effect="plain" size="small">
                      {{ ORDER_ITEM_STATUS_LABELS[item.status as OrderItem['status']] }}
                    </el-tag>
                  </template>
                </el-table-column>
                <el-table-column v-if="canOperate" label="操作" width="200" fixed="right">
                  <template #default="{ row: item }">
                    <el-button v-if="item.status === 'pending'" link type="primary" @click="verify(item)">核验付款</el-button>
                    <el-button v-if="item.status === 'paid_verified'" link type="success" @click="issue(item)">发码</el-button>
                    <el-button v-if="item.status === 'paid_verified'" link type="danger" @click="openRefund(item)">退款</el-button>
                  </template>
                </el-table-column>
              </el-table>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="外部订单号" min-width="220">
          <template #default="{ row }">
            <div class="admin-table-title">
              <strong>{{ row.external_order_id }}</strong>
              <small>{{ row.id.slice(0, 8) }}</small>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="店铺" width="160">
          <template #default="{ row }">
            <span>{{ row.shop_channel ? SHOP_CHANNEL_LABELS[row.shop_channel] : '—' }}</span>
            <br />
            <span class="admin-code">{{ row.external_shop_id || row.shop_id.slice(0, 8) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="来源" width="100">
          <template #default="{ row }">
            <el-tag size="small" effect="plain" :type="row.source === 'demo' ? 'warning' : 'info'">
              {{ row.source === 'demo' ? '演示' : '人工' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="120">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" effect="plain" size="small">
              {{ ORDER_STATUS_LABELS[row.status as OrderStatus] }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="金额" width="120">
          <template #default="{ row }">
            <strong class="order-amount">{{ formatMoney(row.amount) }}</strong>
          </template>
        </el-table-column>
        <el-table-column label="创建时间" width="170">
          <template #default="{ row }">
            <span class="admin-muted">{{ formatDateTime(row.created_at) }}</span>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="还没有订单，先录入一笔" :image-size="72" />
        </template>
      </el-table>

      <div class="admin-pager">
        <el-pagination
          layout="total, prev, pager, next"
          :total="total"
          :page-size="20"
          :current-page="page"
          @current-change="changePage"
        />
      </div>
    </div>

    <el-dialog v-model="orderVisible" title="录入订单" width="720px" append-to-body>
      <el-form label-position="top">
        <div class="order-form__grid">
          <el-form-item label="店铺" required>
            <el-select v-model="orderForm.shop_id" filterable placeholder="先选择店铺" style="width: 100%" @change="onShopChange">
              <el-option
                v-for="shop in shops"
                :key="shop.id"
                :label="`${SHOP_CHANNEL_LABELS[shop.channel]} · ${shop.external_shop_id}`"
                :value="shop.id"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="外部订单号" required>
            <el-input v-model="orderForm.external_order_id" maxlength="120" placeholder="渠道订单号，同一店铺内不可重复" />
          </el-form-item>
        </div>

        <div class="order-form__lines-head">
          <div>
            <strong>订单行</strong>
            <span>数量固定为 1；金额按元填写，提交时自动换算为分。</span>
          </div>
          <el-button link type="primary" @click="addLine">添加订单行</el-button>
        </div>

        <div v-for="(line, index) in orderForm.items" :key="index" class="order-line-card">
          <div class="order-line-card__head">
            <span>订单行 {{ index + 1 }}</span>
            <el-button link type="danger" @click="removeLine(index)">移除</el-button>
          </div>
          <div class="order-line-card__grid">
            <el-form-item label="明细编号" required>
              <el-input v-model="line.external_line_id" maxlength="100" placeholder="例如 LINE-001" />
            </el-form-item>
            <el-form-item label="商品 SKU" required>
              <el-select v-model="line.sku" filterable placeholder="选择该店铺已映射的 SKU" style="width: 100%" @change="onSkuChange(line)">
                <el-option v-for="mapping in shopMappings" :key="mapping.id" :label="mappingLabel(mapping)" :value="mapping.external_sku" />
              </el-select>
            </el-form-item>
            <el-form-item label="金额（元）" required>
              <el-input-number v-model="line.amountYuan" :min="0.01" :max="100000000" :precision="2" :step="1" controls-position="right" style="width: 100%" />
            </el-form-item>
            <el-form-item label="对应课程">
              <el-input :model-value="line.courseTitle || '选择 SKU 后自动带出'" readonly />
            </el-form-item>
          </div>
        </div>

        <el-alert
          v-if="!shopMappings.length && orderForm.shop_id"
          title="该店铺还没有启用中的商品映射，请先到「商品映射」配置 SKU。"
          type="warning"
          show-icon
          :closable="false"
        />
      </el-form>
      <template #footer>
        <el-button @click="orderVisible = false">取消</el-button>
        <el-button type="primary" :loading="orderSubmitting" @click="submitOrder">提交订单</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="codeVisible" title="兑换码已生成" width="520px" :close-on-click-modal="false">
      <el-alert
        title="兑换码明文仅本次展示，关闭后无法找回。请立即安全交付给购买人，不要写入公开日志。"
        type="warning"
        show-icon
        :closable="false"
      />
      <div class="code-reveal">
        <span class="code-reveal__label">{{ codeCourse || '课程兑换码' }}</span>
        <code class="code-reveal__value">{{ codePlaintext || '未返回明文，请检查接口' }}</code>
        <el-button size="small" @click="copyCode">复制兑换码</el-button>
      </div>
      <p class="code-reveal__notice">{{ codeNotice }}</p>
      <template #footer>
        <el-button type="primary" @click="codeVisible = false">我已安全保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="refundVisible" title="登记退款并撤权" width="520px" append-to-body>
      <el-alert
        title="请先在购买渠道完成实际退款，再在此登记。提交后会作废未使用兑换码，并撤销该订单行关联的学习权益。"
        type="warning"
        show-icon
        :closable="false"
        style="margin-bottom: 14px"
      />
      <el-form label-position="top">
        <el-form-item label="退款金额">
          <el-input :model-value="formatMoney(refundForm.amount)" readonly />
        </el-form-item>
        <el-form-item label="渠道退款编号" required>
          <el-input v-model="refundForm.external_refund_id" maxlength="150" placeholder="渠道侧的退款单号，全局唯一" />
        </el-form-item>
        <el-form-item label="退款原因" required>
          <el-input v-model="refundForm.reason" type="textarea" :rows="3" maxlength="300" show-word-limit placeholder="至少 2 个字" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="refundVisible = false">取消</el-button>
        <el-button type="danger" :loading="refundSubmitting" @click="submitRefund">确认退款并撤权</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.order-amount {
  color: #1d1d1f;
  font-size: 13px;
}

.order-lines {
  padding: 8px 16px 16px 48px;
  background: #f5f5f7;
}

.order-form__grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}

.order-form__lines-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin: 4px 0 10px;
}

.order-form__lines-head strong {
  color: #1d1d1f;
  font-size: 13px;
}

.order-form__lines-head span {
  margin-left: 8px;
  color: #86868b;
  font-size: 10px;
}

.order-line-card {
  margin-bottom: 10px;
  padding: 14px;
  border: 1px solid #d2d2d7;
  border-radius: 10px;
  background: #f5f5f7;
}

.order-line-card__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
  color: #6e6e73;
  font-size: 11px;
}

.order-line-card__grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0 14px;
}

.code-reveal {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 8px;
  margin-top: 16px;
  padding: 16px;
  border: 1px dashed #cce4ff;
  border-radius: 10px;
  background: #f5f5f7;
}

.code-reveal__label {
  color: #6e6e73;
  font-size: 11px;
}

.code-reveal__value {
  color: #1d1d1f;
  font-family: 'SFMono-Regular', Consolas, monospace;
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 0.06em;
  word-break: break-all;
}

.code-reveal__notice {
  margin: 10px 0 0;
  color: #86868b;
  font-size: 10px;
  line-height: 1.7;
}
</style>
