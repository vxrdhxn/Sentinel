import { expect, it } from 'vitest'

import { EXAMPLE_LINES, type ExampleLine } from './exampleFile.ts'
import {
  createInspectionReducer,
  inspectionStage,
  startInspection,
  type InspectionAction,
} from './inspection.ts'
import { riskWidth } from './riskWidth.ts'

const reduce = createInspectionReducer(EXAMPLE_LINES)
const END = EXAMPLE_LINES.length - 1

function play(...actions: InspectionAction[]) {
  return actions.reduce(reduce, startInspection(EXAMPLE_LINES))
}

const down: InspectionAction = { type: 'cross', from: 0, to: END }
const up: InspectionAction = { type: 'cross', from: END, to: 0 }

function rotate(id: string): InspectionAction {
  return { type: 'rotate', id }
}

it('exposes only the credentials the lamp has crossed', () => {
  expect(play({ type: 'cross', from: 0, to: 5 })).toEqual({
    database: 'exposed',
    cloud: 'hidden',
    refund: 'hidden',
  })
  expect(inspectionStage(play(down))).toBe('found')
})

it('does not count a fix as proven until the line is read again', () => {
  const rotated = play(down, rotate('database'), rotate('cloud'), rotate('refund'))
  expect(inspectionStage(rotated)).toBe('unproven')
  expect(inspectionStage(reduce(rotated, up))).toBe('clear')
})

it('still finds what was not rotated on the second pass', () => {
  const state = play(down, rotate('database'), up)
  expect(state).toEqual({ database: 'verified', cloud: 'exposed', refund: 'exposed' })
  expect(inspectionStage(state)).toBe('remaining')
})

it('needs the lamp to leave a line and come back before proving it', () => {
  const underLamp = play({ type: 'cross', from: 0, to: 5 }, rotate('database'))
  expect(reduce(underLamp, { type: 'cross', from: 5, to: 6 }).database).toBe('rotated')
  expect(reduce(underLamp, { type: 'cross', from: 6, to: 5 }).database).toBe('verified')
})

it('cannot rotate a credential that has not been found', () => {
  expect(play(rotate('database')).database).toBe('hidden')
})

it('names every credential exactly as its line spells it', () => {
  const withSecret = EXAMPLE_LINES.filter(
    (line): line is Required<ExampleLine> => line.secret !== undefined,
  )
  expect(withSecret).toHaveLength(3)
  withSecret.forEach(({ text, secret }) => {
    expect(text.endsWith(secret.value)).toBe(true)
  })
})

it('widens type with risk, within the font’s range', () => {
  expect(riskWidth(0)).toBe("'wdth' 62")
  expect(riskWidth(100)).toBe("'wdth' 125")
  expect(riskWidth(140)).toBe("'wdth' 125")
})
