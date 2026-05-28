import {
  Box, Checkbox, Chip, Table, TableBody, TableCell,
  TableHead, TableRow, Tooltip, Typography,
} from '@mui/material'

const STATUS_CHIP_PROPS = {
  APPROVED: { color: 'success', variant: 'filled' },
  LOCKED:   { color: 'info',    variant: 'filled' },
  PENDING:  { color: 'warning', variant: 'outlined' },
  WARNING:  { color: 'warning', variant: 'filled' },
  ERROR:    { color: 'error',   variant: 'filled' },
  REJECTED: { color: 'default', variant: 'outlined' },
}

const SCOPE_ABBREVIATION = { 1: 'S1', 2: 'S2', 3: 'S3' }
const SCOPE_COLOR         = { 1: '#7c3aed', 2: '#0369a1', 3: '#b45309' }
const SOURCE_COLOR        = { SAP: '#1a4019', UTILITY: '#0369a1', TRAVEL: '#9d174d' }

/**
 * Format a numeric value with its unit for display in a table cell.
 * @param {number|string} value
 * @param {string} unit
 * @returns {string}
 */
function formatValue(value, unit) {
  const numeric = Number(value)
  if (isNaN(numeric)) return '—'
  return `${numeric.toLocaleString(undefined, { maximumFractionDigits: 1 })} ${unit}`
}

/**
 * Paginated table of NormalizedRecords with bulk selection support.
 *
 * @param {object[]}  records     - Current page of records.
 * @param {Set}       selectedIds - Set of selected record UUIDs.
 * @param {Function}  onToggle    - Called with a record ID to toggle its selection.
 * @param {Function}  onToggleAll - Called with boolean to select/deselect the page.
 * @param {Function}  onRowClick  - Called with a record ID to open the detail panel.
 * @param {string}    activeId    - UUID of the currently open detail record.
 */
export default function RecordsTable({
  records,
  selectedIds,
  onToggle,
  onToggleAll,
  onRowClick,
  activeId,
}) {
  const allSelected = records.length > 0 && records.every((r) => selectedIds.has(r.id))

  return (
    <Box sx={{ overflowX: 'auto' }}>
      <Table size="small" stickyHeader>
        <TableHead>
          <TableRow
            sx={{ '& th': { bgcolor: '#f4f6f4', fontWeight: 700, fontSize: '0.75rem', py: 1 } }}
          >
            <TableCell padding="checkbox" sx={{ width: 44 }}>
              <Checkbox
                size="small"
                checked={allSelected}
                indeterminate={selectedIds.size > 0 && !allSelected}
                onChange={() => onToggleAll(!allSelected)}
              />
            </TableCell>
            <TableCell>Source</TableCell>
            <TableCell>Scope</TableCell>
            <TableCell>Activity</TableCell>
            <TableCell>Facility</TableCell>
            <TableCell>Date</TableCell>
            <TableCell align="right">Original</TableCell>
            <TableCell align="right">Normalised</TableCell>
            <TableCell>Status</TableCell>
            <TableCell sx={{ maxWidth: 180 }}>Note</TableCell>
          </TableRow>
        </TableHead>

        <TableBody>
          {records.map((record) => {
            const isActive   = record.id === activeId
            const isSelected = selectedIds.has(record.id)
            const chipProps  = STATUS_CHIP_PROPS[record.validation_status] || STATUS_CHIP_PROPS.PENDING

            return (
              <TableRow
                key={record.id}
                hover
                selected={isSelected}
                onClick={() => onRowClick(record.id)}
                sx={{
                  cursor: 'pointer',
                  bgcolor: isActive ? '#e8f5e9' : undefined,
                  '&.Mui-selected': { bgcolor: '#f0faf2' },
                  '&.Mui-selected:hover': { bgcolor: '#e8f5e9' },
                }}
              >
                <TableCell padding="checkbox" onClick={(e) => e.stopPropagation()}>
                  <Checkbox
                    size="small"
                    checked={isSelected}
                    onChange={() => onToggle(record.id)}
                  />
                </TableCell>

                <TableCell>
                  <Chip
                    label={record.source_type}
                    size="small"
                    sx={{
                      bgcolor: SOURCE_COLOR[record.source_type] || '#555',
                      color: '#fff',
                      fontWeight: 700,
                      fontSize: '0.65rem',
                    }}
                  />
                </TableCell>

                <TableCell>
                  <Typography
                    variant="caption"
                    fontWeight={700}
                    sx={{ color: SCOPE_COLOR[record.scope] }}
                  >
                    {SCOPE_ABBREVIATION[record.scope]}
                  </Typography>
                </TableCell>

                <TableCell>
                  <Typography variant="body2" fontSize="0.8rem">
                    {record.activity_type}
                  </Typography>
                </TableCell>

                <TableCell sx={{ maxWidth: 140 }}>
                  <Tooltip title={record.facility_name || ''}>
                    <Typography
                      variant="caption"
                      color="text.secondary"
                      sx={{
                        display: 'block',
                        overflow: 'hidden',
                        textOverflow: 'ellipsis',
                        whiteSpace: 'nowrap',
                      }}
                    >
                      {record.facility_name || '—'}
                    </Typography>
                  </Tooltip>
                </TableCell>

                <TableCell>
                  <Typography variant="caption" sx={{ fontFamily: 'monospace' }}>
                    {record.activity_date}
                  </Typography>
                </TableCell>

                <TableCell align="right">
                  <Typography variant="caption" sx={{ fontFamily: 'monospace', whiteSpace: 'nowrap' }}>
                    {formatValue(record.original_value, record.original_unit)}
                  </Typography>
                </TableCell>

                <TableCell align="right">
                  <Typography variant="caption" sx={{ fontFamily: 'monospace', whiteSpace: 'nowrap' }}>
                    {formatValue(record.normalized_value, record.normalized_unit)}
                  </Typography>
                </TableCell>

                <TableCell>
                  <Chip
                    label={record.validation_status}
                    size="small"
                    color={chipProps.color}
                    variant={chipProps.variant}
                    sx={{ fontWeight: 700, fontSize: '0.65rem' }}
                  />
                </TableCell>

                <TableCell sx={{ maxWidth: 180 }}>
                  <Tooltip title={record.first_message || ''}>
                    <Typography
                      variant="caption"
                      color="text.secondary"
                      sx={{
                        display: 'block',
                        overflow: 'hidden',
                        textOverflow: 'ellipsis',
                        whiteSpace: 'nowrap',
                      }}
                    >
                      {record.first_message || '—'}
                    </Typography>
                  </Tooltip>
                </TableCell>
              </TableRow>
            )
          })}

          {records.length === 0 && (
            <TableRow>
              <TableCell colSpan={10} align="center" sx={{ py: 6, color: 'text.secondary' }}>
                No records found. Upload a file or adjust your filters.
              </TableCell>
            </TableRow>
          )}
        </TableBody>
      </Table>
    </Box>
  )
}
