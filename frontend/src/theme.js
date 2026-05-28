import { createTheme } from '@mui/material/styles'

const theme = createTheme({
  palette: {
    primary: {
      main: '#2e9844',
      dark: '#306D29',
      light: '#5bbd70',
      contrastText: '#ffffff',
    },
    secondary: {
      main: '#306D29',
      contrastText: '#ffffff',
    },
    background: {
      default: '#f4f6f4',
      paper: '#ffffff',
    },
    success: { main: '#2e9844' },
    status: {
      pending: '#fef9c3',
      warning: '#ffedd5',
      error: '#fee2e2',
      approved: '#dcfce7',
      rejected: '#f3e8ff',
      locked: '#dbeafe',
    },
  },
  typography: {
    fontFamily: '"Inter", "Roboto", "Helvetica", "Arial", sans-serif',
    h6: { fontWeight: 600 },
    subtitle2: { fontWeight: 600 },
  },
  components: {
    MuiButton: {
      styleOverrides: {
        root: {
          borderRadius: 8,
          textTransform: 'none',
          fontWeight: 600,
        },
      },
    },
    MuiChip: {
      styleOverrides: {
        root: { fontWeight: 600, fontSize: '0.72rem' },
      },
    },
    MuiCard: {
      styleOverrides: {
        root: { borderRadius: 12, boxShadow: '0 1px 4px rgba(0,0,0,0.08)' },
      },
    },
    MuiTableRow: {
      styleOverrides: {
        root: {
          '&:hover': { backgroundColor: '#f0faf2', cursor: 'pointer' },
        },
      },
    },
  },
})

export default theme
