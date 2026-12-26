import type { ComponentType } from 'react'

import { useCentredChild } from '../motion/useCentredChild.ts'
import { ConnectPicture } from './pictures/ConnectPicture.tsx'
import { ContextPicture } from './pictures/ContextPicture.tsx'
import { FirstPassPicture } from './pictures/FirstPassPicture.tsx'
import { ReportPicture } from './pictures/ReportPicture.tsx'
import { RiskPicture } from './pictures/RiskPicture.tsx'
import { RotatePicture } from './pictures/RotatePicture.tsx'
import { SecondPassPicture } from './pictures/SecondPassPicture.tsx'

interface Step {
  title: string
  text: string
  Picture: ComponentType
}

const STEPS: readonly [Step, ...Step[]] = [
  {
    title: 'Point it at your sources.',
    text: 'Register a Git repository, a Kubernetes cluster or an AWS account. Sentinel only reads them. It never changes what it scans.',
    Picture: ConnectPicture,
  },
  {
    title: 'The first pass.',
    text: 'A scan reads every line with Gitleaks and your own rules, in the current files or the whole history. Placeholders and test fixtures count for less.',
    Picture: FirstPassPicture,
  },
  {
    title: 'It pieces the story together.',
    text: 'Which commit added it, whether it is still in the code, who can read the repository, and where else the same secret turned up.',
    Picture: ContextPicture,
  },
  {
    title: 'It ranks the risk and finds the owner.',
    text: 'Every finding gets a score out of 100, with its reasons. The CODEOWNERS file says whose it is.',
    Picture: RiskPicture,
  },
  {
    title: 'It tells you where you work.',
    text: 'A status on the commit, a webhook to your chat or ticket system, or a CI job that stops.',
    Picture: ReportPicture,
  },
  {
    title: 'You rotate it.',
    text: 'Each type of secret comes with its own steps to fix it. Owners, notes and every change of status stay on record.',
    Picture: RotatePicture,
  },
  {
    title: 'The second pass.',
    text: 'The next scan looks again. The fix counts as proven only when the credential is really gone. If it ever comes back, the finding reopens.',
    Picture: SecondPassPicture,
  },
]

/** One credential from leak to proof. The steps scroll; the picture beside them stays. */
export function HowItWorks() {
  const { listRef, centred } = useCentredChild<HTMLOListElement>()
  const active = centred ?? 0
  const { Picture } = STEPS[active] ?? STEPS[0]

  return (
    <section id="how-it-works" aria-labelledby="how-heading" className="landing-anchor">
      <h2
        id="how-heading"
        className="max-w-5xl px-gutter pb-12 text-display font-semibold tracking-tight"
      >
        One leaked password, start to finish.
      </h2>
      <div className="lg:grid lg:grid-cols-2">
        <div className="stage bg-lamp-room lg:order-last">
          {/* A new key plays the picture from its beginning. */}
          <div key={active} className="stage-picture">
            <Picture />
          </div>
          <div aria-hidden="true" className="stage-thread">
            {STEPS.map((step, index) => (
              <span
                key={step.title}
                data-state={
                  index > active ? 'ahead' : index === STEPS.length - 1 ? 'proven' : 'passed'
                }
              />
            ))}
          </div>
        </div>
        <ol ref={listRef} className="px-gutter">
          {STEPS.map((step, index) => (
            <li key={step.title} className="stage-step" data-active={index === active}>
              <h3 className="max-w-lg font-display text-headline font-semibold tracking-tight text-balance">
                {step.title}
              </h3>
              <p className="mt-4 max-w-md text-lg text-muted">{step.text}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  )
}
