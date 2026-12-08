import TextField, { type TextFieldProps } from '@mui/material/TextField'
import { parseMoney } from '../../utils/importValues.ts'

/** A date picker that shows its label above the field even when empty. Value is YYYY-MM-DD or ''. */
export function DateField(props: TextFieldProps) {
  return <TextField {...props} type="date" slotProps={{ inputLabel: { shrink: true } }} />
}

/** An amount in dollars. "$1,234.5" is tidied to "1234.50" when the analyst leaves the field. */
export function MoneyField({ onTidy, ...props }: TextFieldProps & { onTidy: (value: string) => void }) {
  return (
    <TextField
      {...props}
      placeholder="1234.56"
      onBlur={() => {
        const raw = String(props.value ?? '')
        const tidy = parseMoney(raw)
        if (tidy !== null && tidy !== raw) onTidy(tidy)
      }}
      slotProps={{
        htmlInput: { inputMode: 'decimal' },
        input: { startAdornment: <span style={{ marginRight: 4 }}>$</span> },
      }}
    />
  )
}
