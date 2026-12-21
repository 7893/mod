export interface ChartCallbackParam {
  componentType?: string
  seriesType?: string
  seriesIndex?: number
  dataIndex?: number
  name?: string
  value?: unknown
  data?: unknown
  percent?: number
}

export type ChartTooltipParams = ChartCallbackParam | readonly ChartCallbackParam[]

export function firstTooltipParam(params: ChartTooltipParams): ChartCallbackParam | undefined {
  return Array.isArray(params) ? params[0] : (params as ChartCallbackParam)
}

export function numericParamValue(value: unknown): number | null {
  if (typeof value === 'number' && Number.isFinite(value)) return value
  if (typeof value === 'string' && value.trim() !== '') {
    const parsed = Number(value)
    return Number.isFinite(parsed) ? parsed : null
  }
  return null
}

export function tupleValueAt(value: unknown, index: number): unknown {
  return Array.isArray(value) ? value[index] : undefined
}
