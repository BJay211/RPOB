import { FormEvent, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { request } from '../services/api'
import { PasswordInput } from '../ui/PasswordInput'

type RegisterRole = 'principal'
type RegistrationClass = { id: number; name: string; arm: string; subjects: { id: number; name: string }[] }
type AssignmentChoice = { class_id: string; class_name: string; class_arm: string; class_teacher: boolean; subjects: string }

export function RegistrationChoicePage() {
  return <main className="login-shell"><div className="brand-mark">SR</div><p className="eyebrow">Staff access</p>
    <h1>Choose your registration</h1><p className="muted">Teachers can create accounts themselves. Principal accounts activate immediately.</p>
    <div className="stack"><Link className="choice-card" to="/register/teacher"><strong>Create teacher account</strong><span>Register with your name and email, then request your class and subject assignments.</span></Link>
      <Link className="choice-card" to="/register/principal"><strong>Principal / school administrator</strong><span>Create the top-level school account with your name, email, and password. No approval is required.</span></Link>
    </div><p className="auth-links"><Link to="/login">Back to sign in</Link></p>
  </main>
}

export function RegistrationPage({ role }: { role: RegisterRole | 'teacher' }) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [classes, setClasses] = useState<RegistrationClass[]>([])
  const [assignmentChoices, setAssignmentChoices] = useState<AssignmentChoice[]>([
    { class_id: '', class_name: '', class_arm: '', class_teacher: false, subjects: '' },
  ])
  const navigate = useNavigate()
  useEffect(() => {
    if (role !== 'teacher') return
    void request<RegistrationClass[]>('/public/registration-options')
      .then(setClasses)
      .catch((err) => setError(err instanceof Error ? err.message : 'Could not load class options'))
  }, [role])
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setBusy(true)
    const data = new FormData(event.currentTarget)
    try {
      const payload = {
        full_name: data.get('full_name'),
        username: data.get('username'),
        email: data.get('email'),
        password: data.get('password'),
        assignments: assignmentChoices
          .filter((choice) => choice.class_teacher || choice.subjects.trim())
          .map((choice) => ({
            class_id: choice.class_id && choice.class_id !== 'new' ? Number(choice.class_id) : null,
            class_name: choice.class_id === 'new' ? choice.class_name : null,
            class_arm: choice.class_id === 'new' ? choice.class_arm : null,
            class_teacher: choice.class_teacher,
            subjects: choice.subjects.split(',').map((subject) => subject.trim()).filter(Boolean),
          })),
      }
      const principal = role === 'principal'
      const result = await request<{ access_token: string; assignment_status?: string | null }>(principal ? '/auth/principal-signup' : '/auth/teacher-signup', {
        method: 'POST',
        body: JSON.stringify(payload),
      })
      sessionStorage.setItem('access_token', result.access_token)
      if (result.assignment_status === 'pending') {
        sessionStorage.setItem('assignment-request-notice', 'Your class and subject requests were sent to the Admin/Principal for approval. You can sign in now; assigned work will appear after approval.')
      }
      navigate(principal ? '/principal' : '/teacher')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create your account')
    } finally {
      setBusy(false)
    }
  }
  const title = role === 'principal' ? 'Create principal account' : 'Create teacher account'
  return <main className="login-shell"><div className="brand-mark">SR</div><p className="eyebrow">School staff registration</p>
    <h1>{title}</h1><p className="muted">{role === 'principal' ? 'Create the highest-level school account. You can sign in as soon as registration completes.' : 'Choose the classes and subjects you teach. An Admin/Principal reviews and approves these requests before you can access student results.'}</p>
    <form className="stack" onSubmit={submit}>
      <label>Full name<input name="full_name" autoComplete="name" minLength={2} required /></label>
      <label>Username<input name="username" autoComplete="username" minLength={3} required /></label>
      <label>Gmail / email address<input name="email" type="email" autoComplete="email" placeholder="name@gmail.com" required /></label>
      <label>Password (at least 12 characters)<PasswordInput name="password" autoComplete="new-password" minLength={12} required /></label>
      {role === 'teacher' && <fieldset className="assignment-picker"><legend>Your classes and subjects (optional)</legend>
        <p className="muted">Select an existing class or create a new class/arm. Enter the subjects you teach for each class; shared subjects such as Biology are only created once, even when offered to several levels.</p>
        {assignmentChoices.map((choice, index) => <div className="assignment-class" key={index}>
          <label>Class and arm<select value={choice.class_id} onChange={(event) => setAssignmentChoices((current) => current.map((row, rowIndex) => rowIndex === index ? { ...row, class_id: event.target.value } : row))}><option value="">Select class</option>{classes.map((schoolClass) => <option key={schoolClass.id} value={schoolClass.id}>{schoolClass.name} {schoolClass.arm}</option>)}<option value="new">Create a new class</option></select></label>
          {choice.class_id === 'new' && <div className="form-row"><label>Class name<input value={choice.class_name} placeholder="SS1" onChange={(event) => setAssignmentChoices((current) => current.map((row, rowIndex) => rowIndex === index ? { ...row, class_name: event.target.value } : row))} /></label><label>Arm<input value={choice.class_arm} placeholder="A" onChange={(event) => setAssignmentChoices((current) => current.map((row, rowIndex) => rowIndex === index ? { ...row, class_arm: event.target.value } : row))} /></label></div>}
          <label>Subjects taught in this class<input value={choice.subjects} placeholder="Biology, Chemistry" onChange={(event) => setAssignmentChoices((current) => current.map((row, rowIndex) => rowIndex === index ? { ...row, subjects: event.target.value } : row))} /></label>
          <label className="checkbox-label"><input type="checkbox" checked={choice.class_teacher} onChange={(event) => setAssignmentChoices((current) => current.map((row, rowIndex) => rowIndex === index ? { ...row, class_teacher: event.target.checked } : row))} /> I am the class teacher for this class</label>
        </div>)}
        <button type="button" className="secondary" onClick={() => setAssignmentChoices((current) => [...current, { class_id: '', class_name: '', class_arm: '', class_teacher: false, subjects: '' }])}>Add another class</button>
      </fieldset>}
      {error && <p className="error" role="alert">{error}</p>}
      <button disabled={busy}>{busy ? 'Creating account…' : (role === 'principal' ? 'Create principal account' : 'Create teacher account')}</button>
    </form>
    <p className="auth-links"><Link to="/register">Choose a different registration</Link> · <Link to="/login">Sign in</Link></p>
  </main>
}
