import { describe, expect, it } from 'vitest'
import { filterStudents, StudentSearchRow } from './filterStudents'

const students: StudentSearchRow[] = [
  { id: 1, full_name: 'Amina Yusuf', admission_number: 'SS2A-001', school_class_id: 2 },
  { id: 2, full_name: 'David Okafor', admission_number: 'SS2A-002', school_class_id: 2 },
  { id: 3, full_name: 'Amina Bello', admission_number: 'SS1A-001', school_class_id: 1 },
]

describe('filterStudents', () => {
  it('searches names without case sensitivity', () => {
    expect(filterStudents(students, 'amina').map((student) => student.id)).toEqual([1, 3])
  })

  it('searches admission numbers and trims extra spaces', () => {
    expect(filterStudents(students, '  ss2a-002 ').map((student) => student.id)).toEqual([2])
  })

  it('combines class filtering with the search query', () => {
    expect(filterStudents(students, 'amina', '2').map((student) => student.id)).toEqual([1])
  })

  it('returns all students for an empty query and all-classes filter', () => {
    expect(filterStudents(students, '').map((student) => student.id)).toEqual([1, 2, 3])
  })
})
