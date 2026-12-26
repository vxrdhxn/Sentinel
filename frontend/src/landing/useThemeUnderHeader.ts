import { useEffect, useState, type RefObject } from 'react'

/** Only a thin line near the top of the screen, where the header floats. */
const HEADER_LINE = '-5% 0px -94% 0px'

/** Whether the section behind the header is dark. Sections say so with `data-theme`. */
export function useThemeUnderHeader(pageRef: RefObject<HTMLElement | null>): 'light' | 'dark' {
  const [theme, setTheme] = useState<'light' | 'dark'>('light')

  useEffect(() => {
    const sections = pageRef.current?.querySelectorAll<HTMLElement>(':scope > [data-theme]')
    if (!sections || typeof IntersectionObserver === 'undefined') return
    const observer = new IntersectionObserver(
      (entries) => {
        const entering = entries.find((entry) => entry.isIntersecting)
        if (!entering) return
        const section = entering.target as HTMLElement
        setTheme(section.dataset.theme === 'dark' ? 'dark' : 'light')
      },
      { rootMargin: HEADER_LINE },
    )
    sections.forEach((section) => {
      observer.observe(section)
    })
    return () => {
      observer.disconnect()
    }
  }, [pageRef])

  return theme
}
