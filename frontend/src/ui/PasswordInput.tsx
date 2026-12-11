import { useState, type InputHTMLAttributes } from 'react'

type PasswordInputProps = Omit<InputHTMLAttributes<HTMLInputElement>, 'type'>

export function PasswordInput(props: PasswordInputProps) {
  const [visible, setVisible] = useState(false)

  return <span className="password-input-wrap">
    <input {...props} type={visible ? 'text' : 'password'} />
    <button
      className="password-visibility"
      type="button"
      aria-label={visible ? 'Hide password' : 'Show password'}
      aria-pressed={visible}
      onClick={() => setVisible((current) => !current)}
    >
      {visible ? 'Hide' : 'Show'}
    </button>
  </span>
}
