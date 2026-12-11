export type StudentSearchRow = {
  id: number
  full_name: string
  admission_number: string
  school_class_id: number
}

export function filterStudents<T extends StudentSearchRow>(
  students: T[],
  query: string,
  classId = 'all',
): T[] {
  const normalizedQuery = query.trim().toLocaleLowerCase()
  return students.filter((student) => {
    const matchesClass = classId === 'all' || String(student.school_class_id) === classId
    const matchesQuery = !normalizedQuery
      || student.full_name.toLocaleLowerCase().includes(normalizedQuery)
      || student.admission_number.toLocaleLowerCase().includes(normalizedQuery)
    return matchesClass && matchesQuery
  })
}
