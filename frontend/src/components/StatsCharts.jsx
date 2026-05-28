import { Box, Card, CardContent, Typography, Stack } from '@mui/material'
import {
  PieChart, Pie, Cell, Tooltip, ResponsiveContainer,
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Legend,
} from 'recharts'

// ── Colour palettes ──────────────────────────────────────────────
const STATUS_COLORS = {
  PENDING:  '#f59e0b',
  WARNING:  '#f97316',
  ERROR:    '#ef4444',
  APPROVED: '#2e9844',
  REJECTED: '#9ca3af',
  LOCKED:   '#3b82f6',
}

const SCOPE_COLORS  = { 'Scope 1': '#7c3aed', 'Scope 2': '#0369a1', 'Scope 3': '#b45309' }
const SOURCE_COLORS = { SAP: '#1a4019',        UTILITY:  '#0369a1', TRAVEL:   '#9d174d'  }

// ── Custom tooltip shared style ──────────────────────────────────
function CustomTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null
  return (
    <Box sx={{ bgcolor: '#fff', border: '1px solid #e5e7eb', borderRadius: 1.5, p: 1.5, boxShadow: 2 }}>
      {label && <Typography variant="caption" fontWeight={700} display="block" mb={0.5}>{label}</Typography>}
      {payload.map((p) => (
        <Typography key={p.name} variant="caption" display="block" color={p.color || 'text.primary'}>
          {p.name}: <strong>{p.value}</strong>
        </Typography>
      ))}
    </Box>
  )
}

// ── Donut label (centre text) ────────────────────────────────────
function DonutLabel({ cx, cy, total }) {
  return (
    <text x={cx} y={cy} textAnchor="middle" dominantBaseline="central">
      <tspan x={cx} dy="-0.4em" fontSize="22" fontWeight="700" fill="#111">{total}</tspan>
      <tspan x={cx} dy="1.4em" fontSize="11" fill="#6b7280">records</tspan>
    </text>
  )
}

/**
 * Three-chart row summarising the record portfolio at a glance:
 * status breakdown (donut), records by GHG scope (bar), records by source (bar).
 *
 * Renders nothing when stats are null or the total is zero.
 * @param {{ total: number, by_status: object, by_scope: object, by_source: object } | null} stats
 */
export default function StatsCharts({ stats }) {
  if (!stats || stats.total === 0) return null

  // ── Status donut ─────────────────────────────────────────────
  const statusData = Object.entries(stats.by_status || {})
    .filter(([, v]) => v > 0)
    .map(([k, v]) => ({ name: k, value: v, color: STATUS_COLORS[k] || '#ccc' }))

  // ── Scope bar ────────────────────────────────────────────────
  const scopeData = Object.entries(stats.by_scope || {}).map(([k, v]) => ({
    name: `Scope ${k}`,
    Records: v,
  }))

  // ── Source bar ───────────────────────────────────────────────
  const sourceData = Object.entries(stats.by_source || {}).map(([k, v]) => ({
    name: k,
    Records: v,
  }))

  return (
    <Stack direction={{ xs: 'column', md: 'row' }} spacing={2} mb={3}>
      {/* Status donut */}
      <Card sx={{ flex: 1 }}>
        <CardContent>
          <Typography variant="subtitle2" fontWeight={700} mb={1} color="text.secondary">
            BY REVIEW STATUS
          </Typography>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
            <ResponsiveContainer width={160} height={160}>
              <PieChart>
                <Pie
                  data={statusData}
                  cx="50%" cy="50%"
                  innerRadius={48} outerRadius={72}
                  dataKey="value"
                  paddingAngle={2}
                >
                  {statusData.map((entry) => (
                    <Cell key={entry.name} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip content={<CustomTooltip />} />
                <DonutLabel cx={80} cy={80} total={stats.total} />
              </PieChart>
            </ResponsiveContainer>

            {/* Legend */}
            <Box>
              {statusData.map((d) => (
                <Stack key={d.name} direction="row" alignItems="center" spacing={1} mb={0.5}>
                  <Box sx={{ width: 10, height: 10, borderRadius: '50%', bgcolor: d.color, flexShrink: 0 }} />
                  <Typography variant="caption" color="text.secondary" sx={{ minWidth: 64 }}>
                    {d.name}
                  </Typography>
                  <Typography variant="caption" fontWeight={700}>{d.value}</Typography>
                </Stack>
              ))}
            </Box>
          </Box>
        </CardContent>
      </Card>

      {/* Scope bar */}
      <Card sx={{ flex: 1 }}>
        <CardContent>
          <Typography variant="subtitle2" fontWeight={700} mb={1} color="text.secondary">
            BY GHG SCOPE
          </Typography>
          <ResponsiveContainer width="100%" height={160}>
            <BarChart data={scopeData} margin={{ top: 4, right: 8, left: -20, bottom: 0 }} barSize={36}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
              <XAxis dataKey="name" tick={{ fontSize: 12 }} />
              <YAxis tick={{ fontSize: 11 }} allowDecimals={false} />
              <Tooltip content={<CustomTooltip />} />
              <Bar dataKey="Records" radius={[4, 4, 0, 0]}>
                {scopeData.map((entry) => (
                  <Cell key={entry.name} fill={SCOPE_COLORS[entry.name] || '#2e9844'} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </CardContent>
      </Card>

      {/* Source bar */}
      <Card sx={{ flex: 1 }}>
        <CardContent>
          <Typography variant="subtitle2" fontWeight={700} mb={1} color="text.secondary">
            BY DATA SOURCE
          </Typography>
          <ResponsiveContainer width="100%" height={160}>
            <BarChart data={sourceData} margin={{ top: 4, right: 8, left: -20, bottom: 0 }} barSize={36}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
              <XAxis dataKey="name" tick={{ fontSize: 12 }} />
              <YAxis tick={{ fontSize: 11 }} allowDecimals={false} />
              <Tooltip content={<CustomTooltip />} />
              <Bar dataKey="Records" radius={[4, 4, 0, 0]}>
                {sourceData.map((entry) => (
                  <Cell key={entry.name} fill={SOURCE_COLORS[entry.name] || '#2e9844'} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </CardContent>
      </Card>
    </Stack>
  )
}
