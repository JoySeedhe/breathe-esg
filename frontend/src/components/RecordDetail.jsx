import { useState } from 'react'
import {
  Alert, Box, Button, Chip, Divider, IconButton,
  Stack, Table, TableBody, TableCell, TableRow, Tooltip, Typography,
} from '@mui/material'
import {
  Cancel, CheckCircle, Close, Error as ErrorIcon,
  Lock, Pending, Warning,
} from '@mui/icons-material'
import { lockRecord } from '../api'

const STATUS_CHIP_PROPS = {
  APPROVED: { color: 'success', icon: <CheckCircle fontSize="inherit" /> },
  LOCKED:   { color: 'info',    icon: <Lock fontSize="inherit" /> },
  PENDING:  { color: 'warning', icon: <Pending fontSize="inherit" /> },
  WARNING:  { color: 'warning', icon: <Warning fontSize="inherit" /> },
  ERROR:    { color: 'error',   icon: <ErrorIcon fontSize="inherit" /> },
  REJECTED: { color: 'default', icon: <Cancel fontSize="inherit" /> },
}

const SCOPE_COLOR = { 1: '#7c3aed', 2: '#0369a1', 3: '#b45309' }

const AUDIT_ACTION_COLOR = {
  CREATED:  'default',
  APPROVED: 'success',
  REJECTED: 'error',
  LOCKED:   'info',
}

/**
 * A single label/value row in the metadata or core-fields table.
 * @param {string} label
 * @param {React.ReactNode} value
 */
function MetadataRow({ label, value }) {
  return (
    <TableRow>
      <TableCell
        sx={{
          py: 0.4, pr: 1, width: '40%',
          fontWeight: 600, fontSize: '0.75rem',
          color: 'text.secondary', borderBottom: 'none',
        }}
      >
        {label}
      </TableCell>
      <TableCell sx={{ py: 0.4, fontSize: '0.8rem', borderBottom: 'none', wordBreak: 'break-all' }}>
        {value ?? '—'}
      </TableCell>
    </TableRow>
  )
}

/**
 * Side-panel detail view for a single NormalizedRecord.
 *
 * Shows core fields, source-specific metadata, validation messages, and the
 * full audit trail. Exposes a "Lock for Audit" button when the record is APPROVED.
 *
 * @param {object}   record    - Full NormalizedRecord from the detail endpoint.
 * @param {Function} onClose   - Callback to close the panel.
 * @param {Function} onRefresh - Callback to reload the record and table after a mutation.
 */
export default function RecordDetail({ record, onClose, onRefresh }) {
  const [isLocking, setIsLocking] = useState(false)
  const [lockError, setLockError] = useState('')

  if (!record) return null

  /** Transition the current record from APPROVED to LOCKED. */
  async function handleLock() {
    setIsLocking(true)
    setLockError('')
    try {
      await lockRecord(record.id)
      onRefresh?.()
    } catch (err) {
      setLockError(err.response?.data?.error || 'Lock failed.')
    } finally {
      setIsLocking(false)
    }
  }

  const chipProps = STATUS_CHIP_PROPS[record.validation_status] || STATUS_CHIP_PROPS.PENDING

  return (
    <Box sx={{ p: 2.5, height: '100%' }}>
      <Stack direction="row" alignItems="flex-start" justifyContent="space-between" mb={1.5}>
        <Box>
          <Typography variant="subtitle1" fontWeight={700} lineHeight={1.2}>
            {record.activity_type}
          </Typography>
          <Typography variant="caption" color="text.secondary">
            {record.activity_date} · Scope {record.scope}
          </Typography>
        </Box>
        <IconButton size="small" onClick={onClose}>
          <Close fontSize="small" />
        </IconButton>
      </Stack>

      <Stack direction="row" alignItems="center" spacing={1} mb={2}>
        <Chip
          label={record.validation_status}
          color={chipProps.color}
          size="small"
          icon={chipProps.icon}
          sx={{ fontWeight: 700 }}
        />
        {record.facility_name && (
          <Tooltip title={record.facility_name}>
            <Typography
              variant="caption"
              color="text.secondary"
              sx={{ flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}
            >
              {record.facility_name}
            </Typography>
          </Tooltip>
        )}
        {record.validation_status === 'APPROVED' && (
          <Button
            size="small"
            variant="contained"
            color="info"
            startIcon={<Lock />}
            onClick={handleLock}
            disabled={isLocking}
            sx={{ ml: 'auto', fontWeight: 700, whiteSpace: 'nowrap' }}
          >
            {isLocking ? 'Locking…' : 'Lock for Audit'}
          </Button>
        )}
      </Stack>

      {lockError && (
        <Alert severity="error" sx={{ mb: 1.5, borderRadius: 2 }}>
          {lockError}
        </Alert>
      )}

      <Divider sx={{ mb: 1.5 }} />

      <Table size="small">
        <TableBody>
          <MetadataRow label="Source"      value={record.source_type} />
          <MetadataRow
            label="Scope"
            value={
              <Typography variant="body2" fontWeight={700} sx={{ color: SCOPE_COLOR[record.scope] }}>
                Scope {record.scope}
              </Typography>
            }
          />
          <MetadataRow
            label="Original"
            value={`${Number(record.original_value).toLocaleString()} ${record.original_unit}`}
          />
          <MetadataRow
            label="Normalised"
            value={`${Number(record.normalized_value).toLocaleString()} ${record.normalized_unit}`}
          />
          <MetadataRow label="Source file" value={record.raw_source_filename} />
          <MetadataRow
            label="Created"
            value={record.created_at ? new Date(record.created_at).toLocaleString() : null}
          />
        </TableBody>
      </Table>

      {record.validation_messages?.length > 0 && (
        <Box mt={2}>
          <Typography variant="caption" fontWeight={700} color="text.secondary" display="block" mb={0.5}>
            VALIDATION MESSAGES
          </Typography>
          <Stack spacing={0.5}>
            {record.validation_messages.map((message, index) => (
              <Alert
                key={index}
                severity="warning"
                icon={<Warning fontSize="inherit" />}
                sx={{ py: 0.25, borderRadius: 1.5 }}
              >
                <Typography variant="caption">{message}</Typography>
              </Alert>
            ))}
          </Stack>
        </Box>
      )}

      {record.metadata && Object.keys(record.metadata).length > 0 && (
        <Box mt={2}>
          <Typography variant="caption" fontWeight={700} color="text.secondary" display="block" mb={0.5}>
            SOURCE METADATA
          </Typography>
          <Table size="small">
            <TableBody>
              {Object.entries(record.metadata)
                .filter(([, value]) => value !== null && value !== '' && value !== undefined)
                .map(([key, value]) => (
                  <MetadataRow
                    key={key}
                    label={key.replace(/_/g, ' ')}
                    value={typeof value === 'object' ? JSON.stringify(value) : String(value)}
                  />
                ))}
            </TableBody>
          </Table>
        </Box>
      )}

      {record.audit_trail?.length > 0 && (
        <Box mt={2}>
          <Typography variant="caption" fontWeight={700} color="text.secondary" display="block" mb={0.5}>
            AUDIT TRAIL
          </Typography>
          <Stack spacing={0.75}>
            {record.audit_trail.map((entry) => (
              <Box
                key={entry.id}
                sx={{
                  display: 'flex', alignItems: 'flex-start', gap: 1,
                  p: 1, bgcolor: '#f4f6f4', borderRadius: 1.5,
                }}
              >
                <Chip
                  label={entry.action}
                  size="small"
                  color={AUDIT_ACTION_COLOR[entry.action] || 'default'}
                  sx={{ fontWeight: 700, fontSize: '0.65rem', flexShrink: 0 }}
                />
                <Box flex={1} minWidth={0}>
                  <Typography variant="caption" color="text.secondary" display="block">
                    {entry.previous_status && `${entry.previous_status} → `}
                    {entry.new_status}
                    {' · '}{entry.username}
                    {' · '}{new Date(entry.timestamp).toLocaleString()}
                  </Typography>
                  {entry.comment && (
                    <Typography variant="caption" color="text.primary" display="block">
                      "{entry.comment}"
                    </Typography>
                  )}
                </Box>
              </Box>
            ))}
          </Stack>
        </Box>
      )}
    </Box>
  )
}
