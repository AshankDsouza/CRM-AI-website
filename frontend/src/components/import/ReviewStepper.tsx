import { useEffect, useMemo, useRef, useState, type FormEvent, type ReactNode } from 'react'
import Alert from '@mui/material/Alert'
import AlertTitle from '@mui/material/AlertTitle'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Chip from '@mui/material/Chip'
import LinearProgress from '@mui/material/LinearProgress'
import Stack from '@mui/material/Stack'
import type { TextFieldProps } from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { errorMessage } from '../../utils/format.ts'

/** One row of an uploaded file. Every value is text, as the form shows it. */
export interface ReviewItem<V> {
  /** Line in the uploaded file. */
  line: number
  values: V
  /** What was changed automatically, in plain words, so the analyst can check it. */
  fixes: string[]
}

export type StringFields<V> = { [K in keyof V]: string }
export type Errors<V> = Partial<Record<keyof V, string>>

/** What a form's fields need from the stepper. */
export interface FieldContext<V> {
  values: V
  errors: Errors<V>
  setField: (field: keyof V, value: string) => void
  /** Props for an MUI TextField bound to `field`: value, change handler, red error state and message. */
  fieldProps: (field: keyof V, label: string, required?: boolean) => TextFieldProps
}

interface ReviewStepperProps<V extends StringFields<V>> {
  fileName: string
  /** 'claim' or 'payment', used in the wording. */
  noun: string
  items: ReviewItem<V>[]
  validate: (values: V) => Errors<V>
  /** Save one row (one API call). Throw to show an error and stay on the row. */
  save: (values: V) => Promise<unknown>
  /** What a row saves to, e.g. "H02/1895285" or "PMT-243161", to label it new or an update. */
  recordKey: (values: V) => string
  /** recordKey of records already in the system. */
  existingKeys: ReadonlySet<string>
  /** Short description of a row for the summary, e.g. "H02 / 1895285". */
  describe: (values: V) => string
  renderFields: (ctx: FieldContext<V>) => ReactNode
  /** Called when the analyst is done (or stops early), with how many rows were saved. */
  onClose: (savedCount: number) => void
}

type Outcome = 'saved' | 'skipped'

/**
 * Steps through an uploaded file one row at a time. Fields that break a rule are marked red and the row
 * can't be saved until they're fixed; the analyst can also skip a row. Each row is saved on its own, so
 * stopping halfway keeps the ones already saved.
 */
export default function ReviewStepper<V extends StringFields<V>>({
  fileName,
  noun,
  items,
  validate,
  save,
  recordKey,
  existingKeys,
  describe,
  renderFields,
  onClose,
}: ReviewStepperProps<V>) {
  const [index, setIndex] = useState<number>(0)
  const [values, setValues] = useState<V[]>(() => items.map((d) => ({ ...d.values })))
  const [outcomes, setOutcomes] = useState<(Outcome | undefined)[]>(() => items.map(() => undefined))
  const [finished, setFinished] = useState<boolean>(false)
  const [saving, setSaving] = useState<boolean>(false)
  const [serverError, setServerError] = useState<string>('')
  // Records saved during this review, so a later row for the same record is labelled as an update.
  const [savedKeys, setSavedKeys] = useState<ReadonlySet<string>>(() => new Set())
  const topRef = useRef<HTMLDivElement>(null)

  const item = items[index]!
  const current = values[index]!
  const errors = useMemo(() => validate(current), [validate, current])
  const errorCount = Object.keys(errors).length
  const savedCount = outcomes.filter((o) => o === 'saved').length
  const decidedCount = outcomes.filter((o) => o !== undefined).length
  const key = recordKey(current)
  const exists = key !== '' && (existingKeys.has(key) || savedKeys.has(key))
  const plural = (n: number): string => `${n} ${noun}${n === 1 ? '' : 's'}`

  // Each new row starts at the top of the form.
  useEffect(() => {
    topRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }, [index, finished])

  function setField(field: keyof V, value: string): void {
    setValues((all) => all.map((v, i) => (i === index ? { ...v, [field]: value } : v)))
    setServerError('')
  }

  function fieldProps(field: keyof V, label: string, required = false): TextFieldProps {
    return {
      label,
      value: current[field],
      onChange: (e) => setField(field, e.target.value),
      error: field in errors,
      helperText: errors[field] ?? ' ', // the blank keeps every field the same height
      required,
      size: 'small',
      fullWidth: true,
    }
  }

  function goTo(next: number): void {
    setServerError('')
    if (next >= items.length) setFinished(true)
    else setIndex(next)
  }

  function record(outcome: Outcome): void {
    setOutcomes((all) => all.map((o, i) => (i === index ? outcome : o)))
  }

  async function handleSave(e: FormEvent<HTMLFormElement>): Promise<void> {
    e.preventDefault()
    if (errorCount > 0 || saving) return
    setSaving(true)
    setServerError('')
    try {
      await save(current)
      record('saved')
      if (key !== '') setSavedKeys((keys) => new Set(keys).add(key))
      goTo(index + 1)
    } catch (err: unknown) {
      setServerError(errorMessage(err, `Could not save this ${noun}`))
    } finally {
      setSaving(false)
    }
  }

  function handleSkip(): void {
    record('skipped')
    goTo(index + 1)
  }

  function handleStop(): void {
    const left = items.length - decidedCount
    if (left === 0 || window.confirm(`Stop reviewing? ${plural(left)} ${left === 1 ? 'has' : 'have'} not been saved.`)) {
      onClose(savedCount)
    }
  }

  if (finished) {
    const skipped = items.filter((_, i) => outcomes[i] === 'skipped')
    const firstSkipped = outcomes.indexOf('skipped')
    return (
      <Box ref={topRef}>
        <Typography variant="h6" gutterBottom>
          Finished reviewing {fileName}
        </Typography>
        <Alert severity={skipped.length > 0 ? 'warning' : 'success'} sx={{ mb: 2 }}>
          {plural(savedCount)} saved, {skipped.length} skipped.
        </Alert>
        {skipped.length > 0 && (
          <>
            <Typography variant="subtitle2">Skipped (not saved):</Typography>
            <ul>
              {skipped.map((d) => (
                <li key={d.line}>
                  Line {d.line}: {describe(values[items.indexOf(d)]!)}
                </li>
              ))}
            </ul>
          </>
        )}
        <Stack direction="row" spacing={1}>
          {firstSkipped >= 0 && (
            <Button variant="outlined" onClick={() => { setFinished(false); setIndex(firstSkipped) }}>
              Review skipped {noun}s
            </Button>
          )}
          <Button variant="contained" onClick={() => onClose(savedCount)}>
            Done
          </Button>
        </Stack>
      </Box>
    )
  }

  const outcome = outcomes[index]

  return (
    <Box ref={topRef} component="form" noValidate onSubmit={(e) => void handleSave(e)}>
      <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'baseline', flexWrap: 'wrap', gap: 1 }}>
        <Typography variant="h6">
          {noun[0]!.toUpperCase() + noun.slice(1)} {index + 1} of {items.length}
          <Typography component="span" color="text.secondary" sx={{ ml: 1 }}>
            line {item.line} of {fileName}
          </Typography>
        </Typography>
        <Stack direction="row" spacing={1}>
          {outcome && (
            <Chip size="small" color={outcome === 'saved' ? 'success' : 'default'} label={outcome === 'saved' ? 'Saved' : 'Skipped'} />
          )}
          <Chip size="small" variant="outlined" label={exists ? `Will update an existing ${noun}` : `New ${noun}`} />
        </Stack>
      </Stack>
      <LinearProgress variant="determinate" value={(100 * decidedCount) / items.length} sx={{ my: 1.5 }} />

      {item.fixes.length > 0 && (
        <Alert severity="info" sx={{ mb: 2 }}>
          <AlertTitle>Fixed automatically. Please check these.</AlertTitle>
          <ul style={{ margin: 0, paddingLeft: '1.2rem' }}>
            {item.fixes.map((f) => (
              <li key={f}>{f}</li>
            ))}
          </ul>
        </Alert>
      )}
      {errorCount > 0 && (
        <Alert severity="error" sx={{ mb: 2 }}>
          {errorCount} field{errorCount === 1 ? ' needs' : 's need'} fixing before this {noun} can be saved. They are
          marked in red below.
        </Alert>
      )}
      {serverError && (
        <Alert severity="error" sx={{ mb: 2 }} role="alert">
          {serverError}
        </Alert>
      )}

      {renderFields({ values: current, errors, setField, fieldProps })}

      <Stack direction="row" sx={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 1 }}>
        <Stack direction="row" spacing={1}>
          <Button variant="text" disabled={index === 0 || saving} onClick={() => goTo(index - 1)}>
            Back
          </Button>
          <Button variant="text" color="inherit" disabled={saving} onClick={handleStop}>
            Stop reviewing
          </Button>
        </Stack>
        <Stack direction="row" spacing={1}>
          <Button variant="outlined" disabled={saving} onClick={handleSkip}>
            Skip this {noun}
          </Button>
          <Button type="submit" variant="contained" disabled={errorCount > 0 || saving}>
            {saving ? 'Saving…' : index === items.length - 1 ? 'Save and finish' : 'Save and next'}
          </Button>
        </Stack>
      </Stack>
    </Box>
  )
}

/** Fields laid out in titled groups, in a grid that wraps on narrow screens. */
export function FieldSection({ title, children }: { title: string; children: ReactNode }) {
  return (
    <Box sx={{ mb: 1 }}>
      <Typography variant="subtitle2" color="text.secondary" sx={{ mb: 1 }}>
        {title}
      </Typography>
      <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))', columnGap: 2 }}>
        {children}
      </Box>
    </Box>
  )
}
