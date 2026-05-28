import { useState, useRef } from 'react'
import {
  Box, Card, CardContent, Typography, Button, Select, MenuItem,
  FormControl, InputLabel, Alert, Stack, Grid, Chip, Divider,
  Collapse, IconButton, Table, TableBody, TableCell, TableRow,
  TableHead, Tooltip,
} from '@mui/material'
import {
  CloudUpload, ExpandMore, ExpandLess, CheckCircle, Error as ErrorIcon, Schedule,
} from '@mui/icons-material'
import { uploadFile } from '../api'

const SOURCE_TYPES = [
  { value: 'SAP',     label: 'SAP Fuel & Procurement', accept: '.csv' },
  { value: 'UTILITY', label: 'Utility Electricity',     accept: '.csv' },
  { value: 'TRAVEL',  label: 'Corporate Travel',        accept: '.json' },
]

const STATUS_ICON = {
  DONE:       <CheckCircle color="success" fontSize="small" />,
  ERROR:      <ErrorIcon color="error" fontSize="small" />,
  PROCESSING: <Schedule color="warning" fontSize="small" />,
}

export default function FileUpload({ onUploadComplete, recentUploads = [] }) {
  const [sourceType, setSourceType] = useState('SAP')
  const [file, setFile] = useState(null)
  const [uploading, setUploading] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [isHistoryOpen, setIsHistoryOpen] = useState(false)
  const fileRef = useRef()

  const accept = SOURCE_TYPES.find((s) => s.value === sourceType)?.accept || '.csv,.json'

  /** Upload the selected file to the backend and refresh records and stats on success. */
  async function handleUpload() {
    if (!file) return
    setUploading(true)
    setResult(null)
    setError('')
    try {
      const data = await uploadFile(file, sourceType)
      setResult(data)
      setFile(null)
      if (fileRef.current) fileRef.current.value = ''
      onUploadComplete?.()
    } catch (err) {
      setError(err.response?.data?.error || 'Upload failed.')
    } finally {
      setUploading(false)
    }
  }

  return (
    <Card>
      <CardContent>
        <Stack direction="row" alignItems="center" spacing={1} mb={2}>
          <CloudUpload color="primary" />
          <Typography variant="h6" fontWeight={700}>Ingest Data</Typography>
        </Stack>

        <Grid container spacing={2} alignItems="center">
          <Grid item xs={12} sm={4}>
            <FormControl fullWidth size="small">
              <InputLabel>Source Type</InputLabel>
              <Select
                value={sourceType}
                label="Source Type"
                onChange={(e) => { setSourceType(e.target.value); setFile(null) }}
              >
                {SOURCE_TYPES.map((s) => (
                  <MenuItem key={s.value} value={s.value}>{s.label}</MenuItem>
                ))}
              </Select>
            </FormControl>
          </Grid>

          <Grid item xs={12} sm={4}>
            <Box
              component="label"
              htmlFor="file-input"
              sx={{
                display: 'flex', alignItems: 'center', gap: 1,
                border: '1px solid', borderColor: file ? 'primary.main' : '#ccc',
                borderRadius: '4px',
                height: 40,                        // matches MUI size="small"
                px: 1.5, cursor: 'pointer',
                bgcolor: file ? '#f0faf2' : '#fafafa',
                transition: 'border-color 0.15s, background 0.15s',
                overflow: 'hidden',
                '&:hover': { borderColor: 'primary.main', bgcolor: '#f0faf2' },
              }}
            >
              <CloudUpload sx={{ fontSize: 18, color: file ? 'primary.main' : 'action.active', flexShrink: 0 }} />
              <Box sx={{ flex: 1, minWidth: 0 }}>
                <Typography
                  variant="body2"
                  fontWeight={file ? 600 : 400}
                  color={file ? 'primary.main' : 'text.secondary'}
                  noWrap
                >
                  {file ? file.name : `Choose ${accept} file…`}
                </Typography>
                {file && (
                  <Typography variant="caption" color="text.secondary" display="block" lineHeight={1}>
                    {(file.size / 1024).toFixed(1)} KB
                  </Typography>
                )}
              </Box>
              <input
                id="file-input"
                ref={fileRef}
                type="file"
                accept={accept}
                style={{ display: 'none' }}
                onChange={(e) => setFile(e.target.files[0] || null)}
              />
            </Box>
          </Grid>

          <Grid item xs={12} sm={4}>
            <Button
              variant="contained"
              fullWidth
              disabled={!file || uploading}
              onClick={handleUpload}
              startIcon={<CloudUpload />}
              sx={{ height: 40 }}                  /* same height as Select */
            >
              {uploading ? 'Uploading…' : 'Upload & Parse'}
            </Button>
          </Grid>
        </Grid>

        {result && (
          <Alert
            severity={result.error_count > 0 ? 'warning' : 'success'}
            sx={{ mt: 2, borderRadius: 2 }}
            onClose={() => setResult(null)}
          >
            <Typography variant="body2" fontWeight={600}>
              {result.original_filename} — {result.status}
            </Typography>
            <Typography variant="body2">
              {result.row_count} rows parsed · {result.error_count} errors
            </Typography>
            {result.parse_errors?.slice(0, 3).map((e, i) => (
              <Typography key={i} variant="caption" display="block" color="error.main">
                Row {e.row}: {e.error}
              </Typography>
            ))}
          </Alert>
        )}

        {error && (
          <Alert severity="error" sx={{ mt: 2, borderRadius: 2 }} onClose={() => setError('')}>
            {error}
          </Alert>
        )}

        {recentUploads.length > 0 && (
          <Box mt={2}>
            <Divider />
            <Stack
              direction="row" alignItems="center" justifyContent="space-between"
              mt={1.5} sx={{ cursor: 'pointer' }}
              onClick={() => setIsHistoryOpen(!isHistoryOpen)}
            >
              <Typography variant="body2" fontWeight={600} color="text.secondary">
                Upload history ({recentUploads.length})
              </Typography>
              <IconButton size="small">
                {isHistoryOpen ? <ExpandLess /> : <ExpandMore />}
              </IconButton>
            </Stack>

            <Collapse in={isHistoryOpen}>
              <Table size="small" sx={{ mt: 1 }}>
                <TableHead>
                  <TableRow>
                    {['File', 'Source', 'Status', 'Rows', 'Errors', 'Date'].map((h) => (
                      <TableCell key={h} sx={{ fontWeight: 700, py: 0.5, fontSize: '0.75rem' }}>
                        {h}
                      </TableCell>
                    ))}
                  </TableRow>
                </TableHead>
                <TableBody>
                  {recentUploads.map((u) => (
                    <TableRow key={u.id} hover>
                      <TableCell sx={{ py: 0.5, maxWidth: 160, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                        <Tooltip title={u.original_filename}>
                          <Typography variant="caption">{u.original_filename}</Typography>
                        </Tooltip>
                      </TableCell>
                      <TableCell sx={{ py: 0.5 }}>
                        <Chip label={u.source_type} size="small" variant="outlined" sx={{ fontSize: '0.68rem' }} />
                      </TableCell>
                      <TableCell sx={{ py: 0.5 }}>
                        <Stack direction="row" alignItems="center" spacing={0.5}>
                          {STATUS_ICON[u.status]}
                          <Typography variant="caption">{u.status}</Typography>
                        </Stack>
                      </TableCell>
                      <TableCell sx={{ py: 0.5 }} align="right">
                        <Typography variant="caption" fontWeight={600}>{u.row_count}</Typography>
                      </TableCell>
                      <TableCell sx={{ py: 0.5 }} align="right">
                        <Typography variant="caption" fontWeight={600} color={u.error_count > 0 ? 'error.main' : 'text.secondary'}>
                          {u.error_count}
                        </Typography>
                      </TableCell>
                      <TableCell sx={{ py: 0.5 }}>
                        <Typography variant="caption" color="text.secondary">
                          {new Date(u.uploaded_at).toLocaleDateString()}
                        </Typography>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </Collapse>
          </Box>
        )}
      </CardContent>
    </Card>
  )
}
