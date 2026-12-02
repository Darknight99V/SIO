export type Scope = 'section' | 'area' | 'department' | 'global'
export const ROLES: [string, string, Scope][] = [
  ['section_member', 'Músico de sección', 'section'], ['section_head', 'Jefe/a de sección', 'section'],
  ['area_member', 'Miembro de área', 'area'], ['area_head', 'Responsable de área', 'area'],
  ['department_member', 'Miembro de departamento', 'department'], ['department_head', 'Responsable de departamento', 'department'],
  ['coordinator', 'Coordinadora de departamentos', 'global'], ['director', 'Director/a de la orquesta', 'global'],
  ['choir_director', 'Director/a del coro', 'global'],
]
export const scopeOf = (role: string) => ROLES.find(r => r[0] === role)?.[2]
/** Cuerpo que espera la API: solo el ámbito que corresponde al rol. */
export const rolePayload = (role: string, scope: number) => {
  const s = scopeOf(role)
  return { role, ...(s && s !== 'global' ? { [s]: scope } : {}) }
}
