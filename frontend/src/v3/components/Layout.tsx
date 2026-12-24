import { Outlet } from 'react-router-dom';
import Header from './Header';
import Footer from './Footer';

function Layout() {
    return (
        <div className="app-shell">
            <Header />
            <div className="page-main">
                <Outlet />
            </div>
            <Footer />
        </div>
    );
}

export default Layout;
