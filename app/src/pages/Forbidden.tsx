import { useLocation, useNavigate } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'

export default function Forbidden() {
  const navigate = useNavigate()
  const location = useLocation()

  return (
    <div className="flex min-h-[calc(100vh-4rem)] items-center justify-center p-6">
      <Card className="w-full max-w-[480px]">
        <CardContent className="flex flex-col items-center gap-3 py-6 text-center">
          <div className="text-7xl font-bold text-gray-200">403</div>
          <h1 className="text-xl font-semibold text-gray-900">无权限访问</h1>
          <p className="text-sm text-gray-500">您没有权限访问此页面</p>
          <p className="text-xs text-gray-400">{location.pathname}</p>
          <Button className="mt-3" onClick={() => navigate('/')}>
            返回首页
          </Button>
        </CardContent>
      </Card>
    </div>
  )
}
