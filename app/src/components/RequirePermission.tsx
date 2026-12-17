import type { ReactNode } from 'react'
import { useAuth } from '@/contexts/AuthContext'
import Forbidden from '@/pages/Forbidden'
import { Button } from '@/components/ui/button'

export default function RequirePermission({
  permission,
  children,
}: {
  permission?: string
  children: ReactNode
}) {
  const { loading, error, refresh, hasPermission } = useAuth()

  if (loading) {
    return (
      <div className="flex items-center justify-center py-24 text-sm text-gray-500">
        加载中...
      </div>
    )
  }

  if (error) {
    return (
      <div className="flex flex-col items-center justify-center gap-4 py-24">
        <p className="text-sm text-gray-600">{error}</p>
        <Button variant="outline" onClick={() => void refresh()}>
          重试
        </Button>
      </div>
    )
  }

  if (!hasPermission(permission)) {
    return <Forbidden />
  }

  return <>{children}</>
}
