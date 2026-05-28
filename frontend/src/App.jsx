import { useState, useEffect, useCallback } from 'react'
import {
  Box, AppBar, Toolbar, Typography, IconButton, Avatar, Menu, MenuItem,
  Chip, Stack, Grid, Card, CardContent, Divider, Tooltip,
  LinearProgress, FormControl, InputLabel, Select, TextField,
} from '@mui/material'
import {
  EnergySavingsLeaf, Logout, CloudUpload, TableChart, CheckCircle,
  Warning, Error, Lock, Pending, Cancel,
} from '@mui/icons-material'

import Login from './components/Login'
import FileUpload from './components/FileUpload'
import RecordsTable from './components/RecordsTable'
import RecordDetail from './components/RecordDetail'
import StatsCharts from './components/StatsCharts'
import {
  getSession, clearSession,
  fetchRecords, fetchRecordDetail, batchAction, fetchStats,
} from './api'

// ── Status metadata ─────────────────────────────────────────────
const STATUS_META = {
  PENDING:  { label: 'Pending',  color: 'warning',  icon: <Pending fontSize="small" /> },
  WARNING:  { label: 'Warning',  color: 'warning',  icon: <Warning fontSize="small" /> },
  ERROR:    { label: 'Error',    color: 'error',    icon: <Error fontSize="small" /> },
  APPROVED: { label: 'Approved', color: 'success',  icon: <CheckCircle fontSize="small" /> },
  REJECTED: { label: 'Rejected', color: 'default',  icon: <Cancel fontSize="small" /> },
  LOCKED:   { label: 'Locked',   color: 'info',     icon: <Lock fontSize="small" /> },
}

// ── Stat card ────────────────────────────────────────────────────
function StatCard({ label, value, icon, color = 'primary', active, onClick }) {
  return (
    <Card
      onClick={onClick}
      sx={{
        cursor: onClick ? 'pointer' : 'default',
        border: active ? '2px solid' : '2px solid transparent',
        borderColor: active ? `${color}.main` : 'transparent',
        transition: 'all 0.15s',
        '&:hover': onClick ? { transform: 'translateY(-2px)', boxShadow: 3 } : {},
      }}
    >
      <CardContent sx={{ py: 1.5, px: 2, '&:last-child': { pb: 1.5 } }}>
        <Stack direction="row" alignItems="center" justifyContent="space-between">
          <Box>
            <Typography variant="h5" fontWeight={700} color={`${color}.main`}>
              {value ?? '—'}
            </Typography>
            <Typography variant="caption" color="text.secondary" fontWeight={500}>
              {label}
            </Typography>
          </Box>
          <Box sx={{ color: `${color}.main`, opacity: 0.7 }}>{icon}</Box>
        </Stack>
      </CardContent>
    </Card>
  )
}

// ── Batch action bar ─────────────────────────────────────────────
function BatchBar({ selectedCount, onApprove, onReject, comment, onComment, message }) {
  if (selectedCount === 0 && !message) return null
  return (
    <Box
      sx={{
        px: 2, py: 1, bgcolor: '#f0faf2', border: '1px solid #b7dfc0',
        borderRadius: 2, display: 'flex', alignItems: 'center', gap: 2, flexWrap: 'wrap',
      }}
    >
      <Chip
        label={`${selectedCount} selected`}
        color="primary"
        size="small"
        sx={{ fontWeight: 700 }}
      />
      <Box
        component="input"
        placeholder="Comment (optional)…"
        value={comment}
        onChange={(e) => onComment(e.target.value)}
        sx={{
          flex: 1, minWidth: 180, border: '1px solid #ccc', borderRadius: 1,
          px: 1.5, py: 0.75, fontSize: '0.85rem', fontFamily: 'inherit',
          '&:focus': { outline: '2px solid #2e9844' },
        }}
      />
      <Chip
        label="✓ Approve"
        clickable
        color="success"
        disabled={selectedCount === 0}
        onClick={onApprove}
        sx={{ fontWeight: 700 }}
      />
      <Chip
        label="✕ Reject"
        clickable
        color="error"
        variant="outlined"
        disabled={selectedCount === 0}
        onClick={onReject}
        sx={{ fontWeight: 700 }}
      />
      {message && (
        <Typography
          variant="body2"
          color={message.type === 'success' ? 'success.main' : 'error.main'}
          fontWeight={600}
        >
          {message.text}
        </Typography>
      )}
    </Box>
  )
}

// ── Main App ─────────────────────────────────────────────────────
export default function App() {
  const [session, setSession] = useState(getSession())

  // Filters
  const [filterStatus, setFilterStatus] = useState('')
  const [filterScope, setFilterScope]   = useState('')
  const [filterSource, setFilterSource] = useState('')
  const [searchText, setSearchText]     = useState('')

  // Records
  const [records, setRecords]     = useState([])
  const [totalCount, setTotal]    = useState(0)
  const [page, setPage]           = useState(1)
  const [loading, setLoading]     = useState(false)

  // Stats
  const [stats, setStats]         = useState(null)

  // Selection
  const [selectedIds, setSelectedIds] = useState(new Set())
  const [batchComment, setBatchComment] = useState('')
  const [batchMessage, setBatchMessage] = useState(null)

  // Detail panel
  const [detailRecord, setDetailRecord]   = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)

  // User menu
  const [anchorEl, setAnchorEl] = useState(null)

  /** Fetch the current page of records applying all active filters. */
  const loadRecords = useCallback(async () => {
    if (!session) return
    setLoading(true)
    try {
      const params = { page }
      if (filterStatus) params.status = filterStatus
      if (filterScope)  params.scope  = filterScope
      if (filterSource) params.source_type = filterSource
      if (searchText)   params.search = searchText
      const data = await fetchRecords(params)
      setRecords(data.results || [])
      setTotal(data.count || 0)
    } catch {
      setRecords([])
    } finally {
      setLoading(false)
    }
  }, [session, page, filterStatus, filterScope, filterSource, searchText])

  /** Fetch aggregate counts for the stats cards and charts. */
  const loadStats = useCallback(async () => {
    if (!session) return
    try {
      const data = await fetchStats()
      setStats(data)
    } catch { /* non-critical — dashboard degrades gracefully */ }
  }, [session])

  useEffect(() => { loadRecords() }, [loadRecords])
  useEffect(() => { loadStats() }, [loadStats])
  useEffect(() => { setPage(1) }, [filterStatus, filterScope, filterSource, searchText])

  /** Persist the session returned by the login endpoint and re-render as authenticated. */
  function handleLogin(sessionData) {
    setSession(sessionData)
  }

  /** Clear the session from storage and return to the login screen. */
  function handleLogout() {
    clearSession()
    setSession(null)
    setAnchorEl(null)
  }

  /** Toggle selection state for a single record row. */
  function toggleSelect(recordId) {
    setSelectedIds((prev) => {
      const next = new Set(prev)
      next.has(recordId) ? next.delete(recordId) : next.add(recordId)
      return next
    })
  }

  /** Select or deselect all records on the current page. */
  function toggleSelectAll(shouldSelectAll) {
    setSelectedIds(shouldSelectAll ? new Set(records.map((r) => r.id)) : new Set())
  }

  /** Load and display the full detail panel for a single record. */
  async function handleRowClick(recordId) {
    setDetailLoading(true)
    try {
      setDetailRecord(await fetchRecordDetail(recordId))
    } catch { /* detail panel shows nothing — non-blocking */ } finally {
      setDetailLoading(false)
    }
  }

  /** Submit a bulk approve or reject action for all currently selected records. */
  async function handleBatchAction(action) {
    if (!selectedIds.size) return
    setBatchMessage(null)
    try {
      const result = await batchAction([...selectedIds], action, batchComment)
      setBatchMessage({
        type: 'success',
        text: `${action === 'approve' ? 'Approved' : 'Rejected'}: ${result.updated}. Skipped: ${result.skipped}.`,
      })
      setSelectedIds(new Set())
      setBatchComment('')
      loadRecords()
      loadStats()
      if (detailRecord && selectedIds.has(detailRecord.id)) handleRowClick(detailRecord.id)
    } catch (err) {
      setBatchMessage({ type: 'error', text: err.response?.data?.error || err.message })
    }
  }

  // ── Login screen ─────────────────────────────────────────────
  if (!session) return <Login onLogin={handleLogin} />

  const totalPages = Math.ceil(totalCount / 50)
  const statusCounts = stats?.by_status || {}
  const needsReviewCount = (statusCounts.PENDING || 0) + (statusCounts.WARNING || 0) + (statusCounts.ERROR || 0)

  return (
    <Box sx={{ minHeight: '100vh', bgcolor: 'background.default' }}>
      {/* App bar */}
      <AppBar position="sticky" elevation={0} sx={{ bgcolor: '#2e9844', borderBottom: '1px solid #306D29' }}>
        <Toolbar sx={{ gap: 1.5 }}>
          <EnergySavingsLeaf sx={{ fontSize: 28 }} />
          <Box sx={{ flex: 1 }}>
            <Typography variant="h6" fontWeight={700} lineHeight={1}>
              Breathe ESG
            </Typography>
            <Typography variant="caption" sx={{ opacity: 0.8 }}>
              Analyst Review Dashboard
            </Typography>
          </Box>

          <Chip
            label={session.client_name || session.client_slug}
            size="small"
            sx={{ bgcolor: 'rgba(255,255,255,0.15)', color: '#fff', fontWeight: 600 }}
          />

          <Tooltip title="Account">
            <IconButton onClick={(e) => setAnchorEl(e.currentTarget)} sx={{ p: 0.5 }}>
              <Avatar sx={{ width: 32, height: 32, bgcolor: '#306D29', fontSize: '0.85rem' }}>
                {session.username?.[0]?.toUpperCase()}
              </Avatar>
            </IconButton>
          </Tooltip>
          <Menu anchorEl={anchorEl} open={Boolean(anchorEl)} onClose={() => setAnchorEl(null)}>
            <MenuItem disabled sx={{ opacity: 1 }}>
              <Stack>
                <Typography variant="body2" fontWeight={700}>{session.username}</Typography>
                <Typography variant="caption" color="text.secondary">{session.role}</Typography>
              </Stack>
            </MenuItem>
            <Divider />
            <MenuItem onClick={handleLogout}>
              <Logout fontSize="small" sx={{ mr: 1 }} /> Sign out
            </MenuItem>
          </Menu>
        </Toolbar>
      </AppBar>

      {loading && <LinearProgress color="primary" sx={{ height: 2 }} />}

      <Box sx={{ maxWidth: 1600, mx: 'auto', px: { xs: 2, md: 3 }, py: 3 }}>

        {/* Stats row */}
        {stats && (
          <Grid container spacing={2} mb={3}>
            <Grid item xs={6} sm={4} md={2}>
              <StatCard label="Total Records" value={stats.total} icon={<TableChart />} color="primary" />
            </Grid>
            <Grid item xs={6} sm={4} md={2}>
              <StatCard
                label="Needs Review"
                value={needsReviewCount}
                icon={<Pending />}
                color="warning"
                active={filterStatus === 'PENDING'}
                onClick={() => setFilterStatus(filterStatus === 'PENDING' ? '' : 'PENDING')}
              />
            </Grid>
            <Grid item xs={6} sm={4} md={2}>
              <StatCard
                label="Warnings"
                value={statusCounts.WARNING || 0}
                icon={<Warning />}
                color="warning"
                active={filterStatus === 'WARNING'}
                onClick={() => setFilterStatus(filterStatus === 'WARNING' ? '' : 'WARNING')}
              />
            </Grid>
            <Grid item xs={6} sm={4} md={2}>
              <StatCard
                label="Errors"
                value={statusCounts.ERROR || 0}
                icon={<Error />}
                color="error"
                active={filterStatus === 'ERROR'}
                onClick={() => setFilterStatus(filterStatus === 'ERROR' ? '' : 'ERROR')}
              />
            </Grid>
            <Grid item xs={6} sm={4} md={2}>
              <StatCard
                label="Approved"
                value={statusCounts.APPROVED || 0}
                icon={<CheckCircle />}
                color="success"
                active={filterStatus === 'APPROVED'}
                onClick={() => setFilterStatus(filterStatus === 'APPROVED' ? '' : 'APPROVED')}
              />
            </Grid>
            <Grid item xs={6} sm={4} md={2}>
              <StatCard
                label="Locked"
                value={statusCounts.LOCKED || 0}
                icon={<Lock />}
                color="info"
                active={filterStatus === 'LOCKED'}
                onClick={() => setFilterStatus(filterStatus === 'LOCKED' ? '' : 'LOCKED')}
              />
            </Grid>
          </Grid>
        )}

        {/* Charts */}
        <StatsCharts stats={stats} />

        {/* Upload + history */}
        <FileUpload
          onUploadComplete={() => { loadRecords(); loadStats() }}
          recentUploads={stats?.recent_uploads || []}
        />

        {/* Records section */}
        <Card sx={{ mt: 3 }}>
          <CardContent sx={{ pb: '12px !important' }}>
            {/* Records heading */}
            <Stack direction="row" alignItems="center" spacing={1} mb={2}>
              <TableChart color="primary" />
              <Typography variant="h6" fontWeight={700}>Records</Typography>
              <Chip
                label={loading ? '…' : `${totalCount}`}
                size="small"
                color="primary"
                variant="outlined"
              />
            </Stack>

            {/* Filters — full-width on mobile, inline on sm+ */}
            <Grid container spacing={1.5} mb={2}>
              <Grid item xs={6} sm={3} md={2}>
                <FormControl fullWidth size="small">
                  <InputLabel>Status</InputLabel>
                  <Select
                    value={filterStatus}
                    label="Status"
                    onChange={(e) => setFilterStatus(e.target.value)}
                  >
                    <MenuItem value="">All</MenuItem>
                    <MenuItem value="PENDING">Pending</MenuItem>
                    <MenuItem value="WARNING">Warning</MenuItem>
                    <MenuItem value="ERROR">Error</MenuItem>
                    <MenuItem value="APPROVED">Approved</MenuItem>
                    <MenuItem value="REJECTED">Rejected</MenuItem>
                    <MenuItem value="LOCKED">Locked</MenuItem>
                  </Select>
                </FormControl>
              </Grid>

              <Grid item xs={6} sm={3} md={2}>
                <FormControl fullWidth size="small">
                  <InputLabel>Scope</InputLabel>
                  <Select
                    value={filterScope}
                    label="Scope"
                    onChange={(e) => setFilterScope(e.target.value)}
                  >
                    <MenuItem value="">All Scopes</MenuItem>
                    <MenuItem value="1">Scope 1</MenuItem>
                    <MenuItem value="2">Scope 2</MenuItem>
                    <MenuItem value="3">Scope 3</MenuItem>
                  </Select>
                </FormControl>
              </Grid>

              <Grid item xs={6} sm={3} md={2}>
                <FormControl fullWidth size="small">
                  <InputLabel>Source</InputLabel>
                  <Select
                    value={filterSource}
                    label="Source"
                    onChange={(e) => setFilterSource(e.target.value)}
                  >
                    <MenuItem value="">All Sources</MenuItem>
                    <MenuItem value="SAP">SAP</MenuItem>
                    <MenuItem value="UTILITY">Utility</MenuItem>
                    <MenuItem value="TRAVEL">Travel</MenuItem>
                  </Select>
                </FormControl>
              </Grid>

              <Grid item xs={6} sm={3} md={4}>
                <TextField
                  fullWidth
                  size="small"
                  placeholder="Search activity or facility…"
                  value={searchText}
                  onChange={(e) => setSearchText(e.target.value)}
                />
              </Grid>
            </Grid>

            {/* Batch actions */}
            <BatchBar
              selectedCount={selectedIds.size}
              onApprove={() => handleBatchAction('approve')}
              onReject={() => handleBatchAction('reject')}
              comment={batchComment}
              onComment={setBatchComment}
              message={batchMessage}
            />
          </CardContent>

          {/* Table + Detail */}
          <Box sx={{ display: 'flex', overflow: 'hidden' }}>
            <Box sx={{ flex: detailRecord ? '0 0 60%' : '1 1 100%', overflow: 'auto' }}>
              <RecordsTable
                records={records}
                selectedIds={selectedIds}
                onToggle={toggleSelect}
                onToggleAll={toggleSelectAll}
                onRowClick={handleRowClick}
                activeId={detailRecord?.id}
              />
              {/* Pagination */}
              {totalPages > 1 && (
                <Stack direction="row" justifyContent="center" alignItems="center" spacing={1} py={2}>
                  <Chip
                    label="← Prev"
                    clickable
                    disabled={page <= 1}
                    onClick={() => setPage(page - 1)}
                    variant="outlined"
                  />
                  <Typography variant="body2" color="text.secondary">
                    Page {page} of {totalPages}
                  </Typography>
                  <Chip
                    label="Next →"
                    clickable
                    disabled={page >= totalPages}
                    onClick={() => setPage(page + 1)}
                    variant="outlined"
                  />
                </Stack>
              )}
            </Box>

            {(detailRecord || detailLoading) && (
              <Box
                sx={{
                  flex: '0 0 40%', borderLeft: '1px solid', borderColor: 'divider',
                  overflow: 'auto', maxHeight: '75vh',
                }}
              >
                {detailLoading ? (
                  <Box sx={{ p: 3 }}><LinearProgress /></Box>
                ) : (
                  <RecordDetail
                    record={detailRecord}
                    onClose={() => setDetailRecord(null)}
                    onRefresh={() => {
                      loadRecords()
                      loadStats()
                      handleRowClick(detailRecord.id)
                    }}
                  />
                )}
              </Box>
            )}
          </Box>
        </Card>
      </Box>
    </Box>
  )
}
