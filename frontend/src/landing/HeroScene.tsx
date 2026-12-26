import { Burst } from '../components/Burst.tsx'
import { CardWheel } from './CardWheel.tsx'

interface HeroSceneProps {
  paused: boolean
  onPause: () => void
}

/** The first screen: four words, the mark between them, and a wheel of cards passing below. */
export function HeroScene({ paused, onPause }: HeroSceneProps) {
  return (
    <section aria-label="What Sentinel does" className="hero">
      <div className="hero-words px-gutter">
        <h1 className="hero-title font-display text-display font-normal tracking-tighter">
          <span className="hero-line">
            <span>Finds leaks</span>
          </span>{' '}
          <Burst className="hero-burst" />{' '}
          <span className="hero-line">
            <span>Proves fixes</span>
          </span>
        </h1>
        <p className="hero-text">
          Sentinel reads <span className="soft">Git</span> <span className="soft">Kubernetes</span>{' '}
          and <span className="soft">AWS</span> for passwords and keys, and follows each one until a{' '}
          <span className="soft">second look</span> finds nothing.
        </p>
      </div>
      <CardWheel />
      <button type="button" onClick={onPause} className="pause chip">
        {paused ? 'Play motion' : 'Pause motion'}
      </button>
    </section>
  )
}
