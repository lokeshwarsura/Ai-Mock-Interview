import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import '@fontsource-variable/archivo/standard.css'
import './styles.css'
import App from './App.jsx'
import AuthProvider from './components/AuthProvider.jsx'
import Rescue from './components/Rescue.jsx'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <Rescue>
      <BrowserRouter>
        <AuthProvider>
          <App />
        </AuthProvider>
      </BrowserRouter>
    </Rescue>
  </StrictMode>,
)
