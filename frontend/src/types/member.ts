export type MemberRole = 'admin' | 'editor' | 'viewer'

export interface Member {
  id: string
  name: string
  email: string
  role: string
  status: string
  last_login: string | null
}

export interface AddMemberRequest {
  email: string
  role?: MemberRole
}