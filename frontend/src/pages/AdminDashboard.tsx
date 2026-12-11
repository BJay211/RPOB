import { FormEvent, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { request, SessionUser } from '../services/api'

type Klass = { id: number; name: string; arm: string; class_teacher_id: number | null; class_teacher: string | null }
type Teacher = { id: number; username: string; full_name: string; email: string | null; role: string }
type Subject = { id: number; name: string; course_id: number; course_name: string; school_class_id: number; class_name: string; teacher_id: number | null; teacher_name: string | null }
type Student = { id: number; full_name: string; admission_number: string; school_class_id: number }
type Account = { id: number; username: string; full_name: string; email: string | null; role: string; active: boolean }
type AssignmentRequest = { id: number; teacher: { id: number; full_name: string; email: string | null }; assignments: { class_id: number; class_name: string; class_teacher: boolean; subjects: { id: number; name: string }[] }[] }
export function AdminDashboard({ user }: { user: SessionUser }) {
  const [classes, setClasses] = useState<Klass[]>([])
  const [teachers, setTeachers] = useState<Teacher[]>([])
  const [subjects, setSubjects] = useState<Subject[]>([])
  const [students, setStudents] = useState<Student[]>([])
  const [accounts, setAccounts] = useState<Account[]>([])
  const [assignmentRequests, setAssignmentRequests] = useState<AssignmentRequest[]>([])
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const reload = async () => {
    try {
      const [c, t, s, p, a, r] = await Promise.all([
        request<Klass[]>('/classes'), request<Teacher[]>('/users'), request<Subject[]>('/subjects'), request<Student[]>('/students'),
        request<Account[]>('/accounts'), request<AssignmentRequest[]>('/teacher-assignment-requests'),
      ])
      setClasses(c); setTeachers(t); setSubjects(s); setStudents(p); setAccounts(a); setAssignmentRequests(r)
    } catch (err) { setError(err instanceof Error ? err.message : 'Unable to load administration data') }
  }
  useEffect(() => { void reload() }, [])
  async function create(path: string, body: unknown, event: FormEvent<HTMLFormElement>) {
    const form = event.currentTarget
    event.preventDefault(); setError(''); setNotice('')
    try { await request(path, { method: 'POST', body: JSON.stringify(body) }); setNotice('Saved successfully.'); form.reset(); await reload() }
    catch (err) { setError(err instanceof Error ? err.message : 'Could not save') }
  }
  async function setAccountActive(account: Account) {
    if (account.active && !window.confirm(`Deactivate ${account.full_name}'s account? Their academic history will be retained.`)) return
    setError(''); setNotice('')
    try {
      if (account.active) await request(`/accounts/${account.id}`, { method: 'DELETE' })
      else await request(`/accounts/${account.id}/status`, { method: 'PATCH', body: JSON.stringify({ active: true }) })
      setNotice(account.active ? 'Account deactivated; history was retained.' : 'Account reactivated.')
      await reload()
    } catch (err) { setError(err instanceof Error ? err.message : 'Could not update account') }
  }
  async function decideAssignment(requestId: number, decision: 'approve' | 'reject') {
    setError(''); setNotice('')
    try {
      await request(`/teacher-assignment-requests/${requestId}/${decision}`, { method: 'POST' })
      setNotice(decision === 'approve' ? 'Teacher assignments approved.' : 'Teacher assignment request declined.')
      await reload()
    } catch (err) { setError(err instanceof Error ? err.message : 'Could not review teacher request') }
  }
  const courseGroups = [...subjects.reduce((groups, subject) => {
    const group = groups.get(subject.course_id) ?? { id: subject.course_id, name: subject.course_name, offerings: [] as Subject[] }
    group.offerings.push(subject)
    groups.set(subject.course_id, group)
    return groups
  }, new Map<number, { id: number; name: string; offerings: Subject[] }>()).values()]
  const teacherDuties = new Map(teachers.map((teacher) => [teacher.id, { classes: [] as string[], subjects: [] as string[] }]))
  for (const schoolClass of classes) {
    if (schoolClass.class_teacher_id !== null) {
      teacherDuties.get(schoolClass.class_teacher_id)?.classes.push(`${schoolClass.name} ${schoolClass.arm}`)
    }
  }
  for (const subject of subjects) {
    if (subject.teacher_id !== null) {
      teacherDuties.get(subject.teacher_id)?.subjects.push(`${subject.course_name} · ${subject.class_name}`)
    }
  }
  return <>
    <header className="school-welcome">
      <div className="school-welcome-copy"><p className="eyebrow">{user.role === 'admin' ? 'Administration' : 'School setup'}</p><h1>Welcome, {user.full_name}</h1><p>Everything you need to support your school community, all in one place.</p>
        {user.role === 'admin' && <div className="button-row"><Link className="button-link button-link-soft" to="/admin/students">Explore students <span aria-hidden="true">→</span></Link><Link className="button-link" to="/admin/results">Browse results <span aria-hidden="true">→</span></Link></div>}
      </div>
      <img className="school-welcome-art" src="/school-campus.svg" alt="Illustration of students learning together at school" />
    </header>
    {notice && <p className="success" role="status">{notice}</p>}{error && <p className="error" role="alert">{error}</p>}
    <section className="metrics"><Metric label="Students" count={students.length} detail="Enrolled across the school"/><Metric label="Teachers" count={teachers.length} detail="Active staff accounts"/><Metric label="Classes / arms" count={classes.length} detail="Teaching groups"/><Metric label="Shared subjects" count={courseGroups.length} detail="Unique subjects across levels"/></section>
    <section className="grid">
      <Panel title="Add a subject to classes"><p className="muted">A subject is shared across levels. Add Biology once and offer it to SS1, SS2, SS3, or any combination of classes.</p><form className="stack" onSubmit={e => { const d = new FormData(e.currentTarget); return create('/subjects', { name: d.get('name'), class_ids: d.getAll('class_ids').map(Number) }, e) }}>
        <label>Shared subject name<input name="name" placeholder="Biology" required /></label><fieldset className="assignment-picker"><legend>Offer this subject to</legend>{classes.map(c => <label className="checkbox-label" key={c.id}><input type="checkbox" name="class_ids" value={c.id} /> {c.name} {c.arm}</label>)}{!classes.length && <p className="muted">Classes are managed through the school roster setup.</p>}</fieldset><button disabled={!classes.length}>Create subject offerings</button>
      </form></Panel>
    </section>
    <Panel title="Teaching team"><p className="muted">Each teacher appears once, with class-teacher duties and all subject offerings shown together.</p>
      <div className="teacher-roster">
        {teachers.map((teacher) => {
          const duties = teacherDuties.get(teacher.id) ?? { classes: [], subjects: [] }
          return <article className="teacher-card" key={teacher.id}>
            <span className="teacher-avatar">{teacher.full_name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join('').toUpperCase()}</span>
            <div className="teacher-card-main"><strong>{teacher.full_name}</strong><span>{teacher.email ?? teacher.username}</span>
              <div className="teacher-duty-list">
                {duties.classes.map((name) => <span className="duty-chip class-duty" key={`class-${name}`}>Class teacher · {name}</span>)}
                {duties.subjects.map((name) => <span className="duty-chip subject-duty" key={`subject-${name}`}>{name}</span>)}
                {!duties.classes.length && !duties.subjects.length && <span className="muted">No assignments yet</span>}
              </div>
            </div>
          </article>
        })}
      </div>{!teachers.length && <div className="empty-state">No teachers yet. Invite them to register from the sign-in page.</div>}
    </Panel>
    {!!assignmentRequests.length && <Panel title="Teacher assignment requests"><p className="muted">Review each teacher’s requested class-teacher and subject roles. Approval gives access to results for the selected class/subjects.</p><div className="stack">
      {assignmentRequests.map((row) => <article className="assignment-request" key={row.id}><div><strong>{row.teacher.full_name}</strong><small>{row.teacher.email ?? 'No email'}</small></div>
        <ul>{row.assignments.map((assignment) => <li key={assignment.class_id}><strong>{assignment.class_name}</strong>{assignment.class_teacher ? ' · Class teacher' : ''}{assignment.subjects.length ? ` · Subjects: ${assignment.subjects.map(subject => subject.name).join(', ')}` : ''}</li>)}</ul>
        <div className="button-row"><button onClick={() => void decideAssignment(row.id, 'approve')}>Approve assignments</button><button className="secondary" onClick={() => void decideAssignment(row.id, 'reject')}>Decline</button></div>
      </article>)}
    </div></Panel>}
    <Panel title="Account management"><p className="muted">Delete deactivates access but preserves results and academic history. You can reactivate accounts later.</p><div className="table-wrap"><table><thead><tr><th>Name</th><th>Email</th><th>Username</th><th>Role</th><th>Status</th><th>Action</th></tr></thead><tbody>
      {accounts.map(account => <tr key={account.id}><td>{account.full_name}{account.id === user.id ? ' (you)' : ''}</td><td>{account.email ?? '—'}</td><td>{account.username}</td><td>{account.role.replace(/_/g, ' ')}</td><td><span className={`badge ${account.active ? 'approved' : ''}`}>{account.active ? 'active' : 'inactive'}</span></td><td>{account.id !== user.id && <button className={account.active ? 'danger' : 'secondary'} onClick={() => void setAccountActive(account)}>{account.active ? 'Delete account' : 'Restore account'}</button>}</td></tr>)}
    </tbody></table></div></Panel>
  </>
}

function Metric({ label, count, detail }: { label: string; count: number; detail: string }) { return <article className="metric"><span>{label}</span><strong>{count}</strong><small>{detail}</small></article> }
function Panel({ title, children }: { title: string; children: React.ReactNode }) { return <section className="panel"><h2>{title}</h2>{children}</section> }
