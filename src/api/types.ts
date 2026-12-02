export interface Membership {
  id: number
  role: string
  role_label: string
  section: number | null
  section_name: string | null
  area: number | null
  area_name: string | null
  department: number | null
  department_name: string | null
}
export interface User {
  id: number
  email: string
  full_name: string
  first_name: string
  last_name: string
  phone: string
  instrument: string
  is_active: boolean
  memberships: Membership[]
}
export interface Paginated<T> { count: number; next: string | null; previous: string | null; results: T[] }
export interface Rehearsal {
  id: number
  kind: 'orchestra' | 'choir' | 'joint'
  kind_label: string
  venue: number
  venue_name: string
  starts_at: string
  ends_at: string
  status: 'scheduled' | 'cancelled'
  status_label: string
  notes: string
}
export interface ScoreVersion {
  id: number
  piece: number
  section: number | null
  section_name: string | null
  version_number: number
  kind_label: string
  original_filename: string
}
export interface Piece {
  id: number
  title: string
  composer: string
  ensemble_label: string
  current_versions: ScoreVersion[]
}
export interface Loan {
  id: number
  item_name: string
  quantity: number
  loaned_at: string
  due_date: string
  returned_at: string | null
  is_overdue: boolean
  notes: string
}
export interface Org {
  departments: { id: number; name: string; slug: string; areas: { id: number; name: string; slug: string }[] }[]
  sections: { id: number; name: string; slug: string; kind: 'orchestra' | 'choir' }[]
}
export interface SectionAtt {
  section: number; section_name: string; kind: string; confirmed: boolean
  expected_count: number | null; from_tenerife: number | null; from_la_palma: number | null
}
export interface Attendance {
  sections_expected: number; sections_confirmed: number; is_complete: boolean
  total_expected: number; from_tenerife: number; from_la_palma: number; by_section: SectionAtt[]
}
export interface ChecklistItem {
  id: number; kind: string; title: string; area_name: string; assignee_name: string | null
  assignee: number | null; due_at: string; status: 'pending' | 'done' | 'not_needed'; quantity: number | null; is_overdue: boolean
}
export interface WeekEntry {
  rehearsal: { id: number; kind_label: string; venue: string; starts_at: string; ends_at: string }
  attendance: Attendance
  checklist: ChecklistItem[]
  progress: { total: number; resolved: number; unassigned: number; overdue: number; has_checklist: boolean; is_complete: boolean }
}
export interface Week {
  week_start: string; week_end: string; rehearsals: WeekEntry[]
  summary: { rehearsals: number; checklists_complete: number; percentage_complete: number | null }
}
export interface InventoryItem {
  id: number; name: string; category: string; category_label: string; code: string | null; brand: string
  quantity: number; on_loan_quantity: number; available_quantity: number
  condition: string; condition_label: string; location: string
}
export interface AdminLoan extends Loan { item: number; borrower: number; borrower_name: string }
export interface UserLite { id: number; full_name: string; email: string }
