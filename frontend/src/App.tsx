import { lazy, Suspense, useEffect } from 'react';
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider, useAuth } from './v3/AuthContext';
import { canAccessPath } from './v3/navigation';
import Layout from './v3/components/Layout';
import HomePage from './v3/pages/HomePage';
import { LoginPage, OidcCallbackPage } from './v3/pages/LoginPage';
import { RegisterPage } from './v3/pages/RegisterPage';
import { DocumentsPage } from './v3/pages/DocumentsPage';
import { GeneratePage } from './v3/pages/GeneratePage';
import { ReviewPage } from './v3/pages/ReviewPage';
import { BankAndExamsPage } from './v3/pages/BankAndExamsPage';
import { AdminAuditPage } from './v3/pages/AdminAuditPage';
const WorkspacePage=lazy(()=>import('./v3/pages/WorkspacePage').then(m=>({default:m.WorkspacePage})));

const AboutPage = lazy(() => import('./v3/pages/AboutPage'));
const GuidePage = lazy(() => import('./v3/pages/GuidePage'));
const client = new QueryClient({defaultOptions:{queries:{retry:1,staleTime:5000}}});
const aliases:Record<string,string> = {
  '/login':'/dang-nhap','/documents':'/quan-ly-tai-lieu','/generate':'/sinh-cau-hoi',
  '/review':'/kiem-duyet','/bank-exams':'/lam-de-thi','/admin':'/danh-muc',
};
function Gate({children}:{children:React.ReactNode}) {
  const {user,loading} = useAuth();
  const {pathname} = useLocation();
  useEffect(()=>{
    if (!loading && !user && !canAccessPath(null,pathname)) sessionStorage.setItem('qbank-return',pathname);
  },[user,loading,pathname]);
  if(loading) return <p role="status" className="route-loading">Đang kiểm tra phiên đăng nhập...</p>;
  if (!user && !canAccessPath(null, pathname)) return <Navigate to="/dang-nhap" replace/>;
  if (!canAccessPath(user,pathname)) return <p role="alert" className="route-loading">Bạn không có quyền truy cập trang này.</p>;
  return children;
}
function Start(){
  const {user,loading}=useAuth();
  if (loading) return <p role="status">Đang kiểm tra phiên đăng nhập...</p>;
  return <Navigate replace to={user?.role==='ADMIN'?'/tong-quan':'/trang-chu'}/>;
}
export default function App() {
  return <QueryClientProvider client={client}><AuthProvider><BrowserRouter>
    <Suspense fallback={<div className="route-loading" role="status">Đang tải trang...</div>}>
      <Routes>
        <Route path="/" element={<Start/>}/>
        <Route path="/auth/callback" element={<OidcCallbackPage/>}/>
        <Route path="/dang-nhap" element={<LoginPage/>}/>
        <Route path="/dang-ky" element={<RegisterPage/>}/>
        {Object.entries(aliases).map(([path,to])=><Route key={path} path={path} element={<Navigate to={to} replace/>}/>)}
        <Route element={<Gate><Layout/></Gate>}>
          <Route path="/trang-chu" element={<HomePage/>}/>
          <Route path="/gioi-thieu" element={<AboutPage/>}/>
          <Route path="/huong-dan" element={<GuidePage/>}/>
          <Route path="/quan-ly-tai-lieu" element={<DocumentsPage/>}/>
          <Route path="/sinh-cau-hoi" element={<GeneratePage/>}/>
          <Route path="/kiem-duyet" element={<ReviewPage/>}/>
          <Route path="/lam-de-thi" element={<BankAndExamsPage/>}/>
          <Route path="/lam-de-thi/:examId" element={<BankAndExamsPage/>}/>
          <Route path="/danh-muc" element={<AdminAuditPage/>}/>
          {['ho-so','lien-he','quan-ly','quan-ly-hoc-phan','tong-ket','lich-cong-viec','tong-quan','duyet-ai',
            'quan-ly-nguoi-dung','nhat-ky-he-thong','quan-ly-job','quan-ly-moodle'].map(path=>
            <Route key={path} path={'/'+path} element={<WorkspacePage key={path} screen={path}/>}/>)}
        </Route>
        <Route path="*" element={<Navigate to="/" replace/>}/>
      </Routes>
    </Suspense>
  </BrowserRouter></AuthProvider></QueryClientProvider>;
}
