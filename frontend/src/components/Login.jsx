import { useState } from 'react'
import {
  Box, Button, Card, CardContent, Divider, IconButton,
  InputAdornment, Stack, TextField, Typography,
} from '@mui/material'
import { EnergySavingsLeaf, LockOutlined, PersonOutline, Visibility, VisibilityOff } from '@mui/icons-material'
import { Alert } from '@mui/material'
import { login } from '../api'

/**
 * Full-page login screen with the Breathe ESG brand and a sign-in form.
 *
 * On successful authentication, calls onLogin with the session payload so
 * the parent (App) can transition to the authenticated dashboard view.
 *
 * @param {Function} onLogin - Receives the session object on successful login.
 */
export default function Login({ onLogin }) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [isLoading, setIsLoading] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')

  /** Submit credentials to the login endpoint and persist the session on success. */
  async function handleSubmit(event) {
    event.preventDefault()
    setErrorMessage('')
    setIsLoading(true)
    try {
      const session = await login(username, password)
      onLogin(session)
    } catch (err) {
      setErrorMessage(err.response?.data?.error || 'Invalid username or password.')
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <Box
      sx={{
        minHeight: '100vh',
        background: 'linear-gradient(135deg, #2e9844 0%, #306D29 60%, #1a4019 100%)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        px: 2,
      }}
    >
      <Box sx={{ width: '100%', maxWidth: 420 }}>
        <Stack alignItems="center" spacing={1} mb={3}>
          <Box
            sx={{
              width: 56, height: 56, borderRadius: '50%',
              background: 'rgba(255,255,255,0.15)',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
            }}
          >
            <EnergySavingsLeaf sx={{ color: '#fff', fontSize: 32 }} />
          </Box>
          <Typography variant="h5" fontWeight={700} color="white">
            Breathe ESG
          </Typography>
          <Typography variant="body2" color="rgba(255,255,255,0.75)">
            Analyst Review Dashboard
          </Typography>
        </Stack>

        <Card elevation={8} sx={{ borderRadius: 3 }}>
          <CardContent sx={{ p: 4 }}>
            <Typography variant="h6" fontWeight={700} mb={0.5}>
              Sign in
            </Typography>
            <Typography variant="body2" color="text.secondary" mb={3}>
              Enter your credentials to access the dashboard.
            </Typography>

            <form onSubmit={handleSubmit}>
              <Stack spacing={2.5}>
                <TextField
                  label="Username"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  fullWidth
                  required
                  autoComplete="username"
                  autoFocus
                  InputProps={{
                    startAdornment: (
                      <InputAdornment position="start">
                        <PersonOutline color="action" />
                      </InputAdornment>
                    ),
                  }}
                />

                <TextField
                  label="Password"
                  type={showPassword ? 'text' : 'password'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  fullWidth
                  required
                  autoComplete="current-password"
                  InputProps={{
                    startAdornment: (
                      <InputAdornment position="start">
                        <LockOutlined color="action" />
                      </InputAdornment>
                    ),
                    endAdornment: (
                      <InputAdornment position="end">
                        <IconButton
                          onClick={() => setShowPassword(!showPassword)}
                          edge="end"
                          tabIndex={-1}
                        >
                          {showPassword ? <VisibilityOff /> : <Visibility />}
                        </IconButton>
                      </InputAdornment>
                    ),
                  }}
                />

                {errorMessage && (
                  <Alert severity="error" sx={{ borderRadius: 2 }}>
                    {errorMessage}
                  </Alert>
                )}

                <Button
                  type="submit"
                  variant="contained"
                  size="large"
                  fullWidth
                  disabled={isLoading}
                  sx={{ py: 1.5, fontWeight: 700, fontSize: '1rem' }}
                >
                  {isLoading ? 'Signing in…' : 'Sign in'}
                </Button>
              </Stack>
            </form>

            <Divider sx={{ my: 3 }} />
            <Typography variant="caption" color="text.secondary" display="block" textAlign="center">
              Breathe ESG · Analyst Dashboard · 2026
            </Typography>
          </CardContent>
        </Card>
      </Box>
    </Box>
  )
}
