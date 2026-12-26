interface ChoiceProps<Value> {
  legend: string
  options: readonly { value: Value; label: string }[]
  value: Value
  onChange: (value: Value) => void
}

/** One choice out of a few, as a row of radio buttons. */
export function Choice<Value extends string | boolean>({
  legend,
  options,
  value,
  onChange,
}: ChoiceProps<Value>) {
  return (
    <fieldset>
      <legend className="mb-2 text-sm text-muted">{legend}</legend>
      <div className="flex flex-wrap gap-1">
        {options.map((option) => (
          <label
            key={option.label}
            className="cursor-pointer rounded-sm bg-surface-muted px-3.5 py-1.5 text-sm font-medium transition-[background-color,color,border-radius] duration-(--motion-base) ease-(--motion-ease-standard) hover:bg-border has-checked:rounded-full has-checked:bg-fg has-checked:text-bg has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent-ink"
          >
            <input
              type="radio"
              name={legend}
              checked={option.value === value}
              onChange={() => {
                onChange(option.value)
              }}
              className="sr-only"
            />
            {option.label}
          </label>
        ))}
      </div>
    </fieldset>
  )
}
