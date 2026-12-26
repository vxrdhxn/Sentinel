import { useEffect, useRef } from 'react'
import { ScrollRestoration, type Location } from 'react-router'

import { DoorsScene } from '../landing/DoorsScene.tsx'
import { FactsStrip } from '../landing/FactsStrip.tsx'
import { FindsScene } from '../landing/FindsScene.tsx'
import { HeroScene } from '../landing/HeroScene.tsx'
import { LandingFooter } from '../landing/LandingFooter.tsx'
import { LandingHeader } from '../landing/LandingHeader.tsx'
import { PlatformScene } from '../landing/PlatformScene.tsx'
import { ProblemScene } from '../landing/ProblemScene.tsx'
import { ProductScene } from '../landing/ProductScene.tsx'
import { SourcesScene } from '../landing/SourcesScene.tsx'
import { StartScene } from '../landing/StartScene.tsx'
import { WordmarkScene } from '../landing/WordmarkScene.tsx'
import { lazyPages } from './lazyPages.ts'

/**
 * Links to a chapter are plain anchors, which all share one history key. With the hash in it,
 * a chapter has no remembered position, so the browser's own jump is left alone.
 */
function scrollKey({ key, hash }: Location): string {
  return key + hash
}

/**
 * What Sentinel is and how it works, for people who are not signed in. Its sections have
 * colours of their own (`data-theme`), whatever theme the reader chose for the app.
 */
export function LandingPage() {
  const pageRef = useRef<HTMLElement>(null)

  // Signing in is the next thing most visitors do.
  useEffect(() => {
    void lazyPages.login.load().catch(() => undefined)
  }, [])

  return (
    <div className="page-area">
      <LandingHeader pageRef={pageRef} />
      <main ref={pageRef} id="main-content">
        <HeroScene />
        <FactsStrip />
        <DoorsScene />
        <ProblemScene />
        <PlatformScene />
        <WordmarkScene />
        <ProductScene />
        <FindsScene />
        <SourcesScene />
        <StartScene />
      </main>
      <LandingFooter />
      <ScrollRestoration getKey={scrollKey} />
    </div>
  )
}
