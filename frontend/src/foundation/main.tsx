import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import '../index.css'
import { applyMotionTokens } from '../motion/tokens.ts'
import { FoundationSheet } from './FoundationSheet.tsx'

const root = document.getElementById('root')
if (!root) throw new Error('Root element #root not found')

applyMotionTokens(document.documentElement)
createRoot(root).render(
  <StrictMode>
    <FoundationSheet />
  </StrictMode>,
)
