import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import '../index.css'
import { applyMotionTokens } from '../motion/tokens.ts'
import { SecondPass } from '../story/SecondPass.tsx'

const root = document.getElementById('root')
if (!root) throw new Error('Root element #root not found')

applyMotionTokens(document.documentElement)
createRoot(root).render(
  <StrictMode>
    <main className="mx-auto max-w-7xl px-gutter py-10">
      <SecondPass />
    </main>
  </StrictMode>,
)
