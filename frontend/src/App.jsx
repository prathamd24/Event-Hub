import { useEffect, lazy, Suspense } from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate, useLocation, useNavigationType } from 'react-router-dom';
import { MotionConfig } from 'framer-motion';
import ProtectedRoute from './components/ProtectedRoute';
import ErrorBoundary from './components/ErrorBoundary';
import LoadingSpinner from './components/LoadingSpinner';
import { initGlobalErrorHandlers } from './services/errorReporter';
import { lazyLoadWithRetry } from './utils/lazyWithRetry';
import { getScrollAction, loadScrollPosition, saveScrollPosition } from './utils/scrollBehavior';
import Navbar from './components/Navbar';
import axios from 'axios';

const lazyPage = (importer) => lazy(() => lazyLoadWithRetry(importer));

// Global error logger for production debugging
axios.interceptors.response.use(
  response => response,
  error => {
    console.error('[Axios Error]', {
      url: error.config?.url,
      method: error.config?.method,
      status: error.response?.status,
      data: error.response?.data,
      message: error.message
    });
    return Promise.reject(error);
  }
);

// Eagerly loaded landing page for fast initial paint
import HomePage from './pages/HomePage';

// Route-level code splitting for secondary, role, and admin pages
const LoginPage = lazyPage(() => import('./pages/LoginPage'));
const RegisterPage = lazyPage(() => import('./pages/RegisterPage'));
const RegisterCollegePage = lazyPage(() => import('./pages/RegisterCollegePage'));
const CollegeDetailPage = lazyPage(() => import('./pages/CollegeDetailPage'));
const ClubDetailPage = lazyPage(() => import('./pages/ClubDetailPage'));
const EventDetailPage = lazyPage(() => import('./pages/EventDetailPage'));
const SearchResultsPage = lazyPage(() => import('./pages/SearchResultsPage'));
const CollegesPage = lazyPage(() => import('./pages/CollegesPage'));
const EventsPage = lazyPage(() => import('./pages/EventsPage'));
const CollegeBlockedPage = lazyPage(() => import('./pages/CollegeBlockedPage'));
const SettingsPage = lazyPage(() => import('./pages/SettingsPage'));
const AdminLoginPage = lazyPage(() => import('./pages/AdminLoginPage'));
const NotificationsPage = lazyPage(() => import('./pages/NotificationsPage'));
const FeedbackPage = lazyPage(() => import('./pages/FeedbackPage'));
const PrivacyPolicy = lazyPage(() => import('./pages/public/PrivacyPolicy'));
const TermsOfService = lazyPage(() => import('./pages/public/TermsOfService'));

// Layouts
const PlatformAdminLayout = lazyPage(() => import('./pages/platform-admin/Layout'));
const CollegeAdminLayout = lazyPage(() => import('./pages/college-panel/Layout'));
const ClubLayout = lazyPage(() => import('./pages/club/Layout'));
const StudentCoordinatorLayout = lazyPage(() => import('./pages/sc/Layout'));
const StudentLayout = lazyPage(() => import('./pages/student/Layout'));

// Platform Admin
const PlatformAdminDashboard = lazyPage(() => import('./pages/platform-admin/Dashboard'));
const PlatformAdminColleges = lazyPage(() => import('./pages/platform-admin/Colleges'));
const PlatformAdminUsers = lazyPage(() => import('./pages/platform-admin/Users'));

// College Admin
const CollegeAdminDashboard = lazyPage(() => import('./pages/college-panel/Dashboard'));
const CollegeAdminClubs = lazyPage(() => import('./pages/college-panel/Clubs'));
const CollegeAdminClubDetail = lazyPage(() => import('./pages/college-panel/ClubDetail'));
const CollegeAdminEvents = lazyPage(() => import('./pages/college-panel/Events'));
const CollegeProfile = lazyPage(() => import('./pages/college-panel/Profile'));
const CollegeAdminRegistrations = lazyPage(() => import('./pages/college-panel/Registrations'));

// Club Coordinator
const ClubDashboard = lazyPage(() => import('./pages/club/Dashboard'));
const ClubEvents = lazyPage(() => import('./pages/club/Events'));
const ClubRegistrations = lazyPage(() => import('./pages/club/Registrations'));

// Student Coordinator
const StudentCoordinatorDashboard = lazyPage(() => import('./pages/sc/Dashboard'));
const StudentCoordinatorEvents = lazyPage(() => import('./pages/sc/Events'));
const ManageEvent = lazyPage(() => import('./pages/sc/ManageEvent'));

// Student
const StudentEvents = lazyPage(() => import('./pages/student/Events'));
const StudentProfile = lazyPage(() => import('./pages/student/Profile'));
const StudentMyEvents = lazyPage(() => import('./pages/student/MyEvents'));
const MyTeams = lazyPage(() => import('./pages/student/MyTeams'));
const Invites = lazyPage(() => import('./pages/student/Invites'));

import ToastContainer from './components/Toast';
import PushNotificationPrompt from './components/PushNotificationPrompt';
import CookieBanner from './components/CookieBanner';
import IdleGuard from './components/IdleGuard';
import DraftRestoreBanner from './components/DraftRestoreBanner';
import { useTelemetry } from './hooks/useTelemetry';

function TelemetryWatcher() {
  useTelemetry();
  return null;
}

function ScrollManager() {
  const location = useLocation();
  const navigationType = useNavigationType();
  const scrollKey = location.key || location.pathname;

  useEffect(() => {
    const save = () => saveScrollPosition(scrollKey, window.scrollY);
    window.addEventListener('scroll', save, { passive: true });
    return () => {
      save();
      window.removeEventListener('scroll', save);
    };
  }, [scrollKey]);

  useEffect(() => {
    const savedY = loadScrollPosition(scrollKey);
    const action = getScrollAction({ navigationType, savedY });
    const raf = window.requestAnimationFrame(() => {
      window.scrollTo({ top: action.y, left: 0, behavior: 'auto' });
    });
    return () => window.cancelAnimationFrame(raf);
  }, [scrollKey, navigationType]);

  return null;
}

function PageTransitionWrapper({ children }) {
  const { pathname } = useLocation();
  return (
    <div key={pathname} className="page-transition">
      {children}
    </div>
  );
}

function App() {
  useEffect(() => {
    initGlobalErrorHandlers();
    if (import.meta.env.VITE_APP_ENV === 'staging') {
      let meta = document.querySelector('meta[name="robots"]');
      if (!meta) {
        meta = document.createElement('meta');
        meta.setAttribute('name', 'robots');
        document.head.appendChild(meta);
      }
      meta.setAttribute('content', 'noindex, nofollow');
    }
  }, []);

  return (
    <ErrorBoundary>
    <MotionConfig reducedMotion="user">
    <Router future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <div className="min-h-screen flex flex-col bg-[#0f172a]">
        <TelemetryWatcher />
        <ScrollManager />
        <Navbar />



        <PageTransitionWrapper>
        <Suspense fallback={<LoadingSpinner />}>
        <Routes>
          {/* ── FULL-BLEED PAGES (no container wrapper, just navbar offset) ── */}
          <Route path="/login" element={<LoginPage />} />
          <Route path="/login/admin" element={<AdminLoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/privacy" element={<PrivacyPolicy />} />
          <Route path="/terms" element={<TermsOfService />} />
          <Route path="/colleges/:id" element={<CollegeDetailPage />} />
          <Route path="/clubs/:id" element={<ClubDetailPage />} />
          <Route path="/events/:id" element={<EventDetailPage />} />

          {/* ── CONTAINED PAGES (max-w-7xl padded container) ── */}
          <Route path="/*" element={
            <main className="flex-1 w-full max-w-7xl mx-auto px-4 md:px-8 pb-8">
              <Routes>
                <Route path="/" element={<HomePage />} />
                <Route path="/register-college" element={<RegisterCollegePage />} />
                <Route path="/colleges" element={<CollegesPage />} />
                <Route path="/events" element={<EventsPage />} />
                <Route path="/search" element={<SearchResultsPage />} />
                <Route path="/college-blocked" element={<CollegeBlockedPage />} />
                <Route path="/settings" element={<SettingsPage />} />
                <Route path="/notifications" element={<ProtectedRoute><NotificationsPage /></ProtectedRoute>} />
                <Route path="/feedback" element={<ProtectedRoute><FeedbackPage /></ProtectedRoute>} />

                {/* PLATFORM ADMIN */}
                <Route path="/platform-admin" element={<ProtectedRoute allowedRoles={['PLATFORM_ADMIN']}><PlatformAdminLayout /></ProtectedRoute>}>
                  <Route path="dashboard" element={<PlatformAdminDashboard />} />
                  <Route path="colleges" element={<PlatformAdminColleges />} />
                  <Route path="users" element={<PlatformAdminUsers />} />
                  <Route index element={<Navigate to="dashboard" replace />} />
                </Route>

                {/* COLLEGE ADMIN */}
                <Route path="/college-panel" element={<ProtectedRoute allowedRoles={['COLLEGE_ADMIN']}><CollegeAdminLayout /></ProtectedRoute>}>
                  <Route path="dashboard" element={<CollegeAdminDashboard />} />
                  <Route path="clubs" element={<CollegeAdminClubs />} />
                  <Route path="clubs/:id" element={<CollegeAdminClubDetail />} />
                  <Route path="events" element={<CollegeAdminEvents />} />
                  <Route path="registrations" element={<CollegeAdminRegistrations />} />
                  <Route path="profile" element={<CollegeProfile />} />
                  <Route index element={<Navigate to="dashboard" replace />} />
                </Route>

                {/* CLUB COORDINATOR & COLLEGE ADMIN GOD MODE */}
                <Route path="/club" element={<ProtectedRoute allowedRoles={['CLUB_COORDINATOR', 'COLLEGE_ADMIN']}><ClubLayout /></ProtectedRoute>}>
                  <Route path="dashboard/:clubId?" element={<ClubDashboard />} />
                  <Route path="events/:clubId?" element={<ClubEvents />} />
                  <Route path="registrations/:clubId?" element={<ClubRegistrations />} />
                  <Route index element={<Navigate to="dashboard" replace />} />
                </Route>

                {/* STUDENT COORDINATOR */}
                <Route path="/sc" element={<ProtectedRoute allowedRoles={['STUDENT']} requireSC={true}><StudentCoordinatorLayout /></ProtectedRoute>}>
                  <Route path="dashboard" element={<StudentCoordinatorDashboard />} />
                  <Route path="events" element={<StudentCoordinatorEvents />} />
                  <Route path="events/:id/manage" element={<ManageEvent />} />
                  <Route index element={<Navigate to="dashboard" replace />} />
                </Route>

                {/* STUDENT */}
                <Route path="/student" element={<ProtectedRoute allowedRoles={['STUDENT', 'STUDENT_COORDINATOR']}><StudentLayout /></ProtectedRoute>}>
                  <Route path="events" element={<StudentEvents />} />
                  <Route path="my-events" element={<StudentMyEvents />} />
                  <Route path="my-teams" element={<MyTeams />} />
                  <Route path="invites" element={<Invites />} />
                  <Route path="profile" element={<StudentProfile />} />
                  <Route index element={<Navigate to="profile" replace />} />
                </Route>

                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </main>
          } />
        </Routes>
        </Suspense>
        </PageTransitionWrapper>

        <PushNotificationPrompt />
        <ToastContainer />
        <IdleGuard />
        <DraftRestoreBanner />
        <CookieBanner />
      </div>
    </Router>
    </MotionConfig>
    </ErrorBoundary>
  );
}

export default App;


