import { useEffect, lazy, Suspense } from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { MotionConfig } from 'framer-motion';
import ProtectedRoute from './components/ProtectedRoute';
import ErrorBoundary from './components/ErrorBoundary';
import LoadingSpinner from './components/LoadingSpinner';
import { initGlobalErrorHandlers } from './services/errorReporter';
import Navbar from './components/Navbar';
import axios from 'axios';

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
const LoginPage = lazy(() => import('./pages/LoginPage'));
const RegisterPage = lazy(() => import('./pages/RegisterPage'));
const RegisterCollegePage = lazy(() => import('./pages/RegisterCollegePage'));
const CollegeDetailPage = lazy(() => import('./pages/CollegeDetailPage'));
const ClubDetailPage = lazy(() => import('./pages/ClubDetailPage'));
const EventDetailPage = lazy(() => import('./pages/EventDetailPage'));
const SearchResultsPage = lazy(() => import('./pages/SearchResultsPage'));
const CollegesPage = lazy(() => import('./pages/CollegesPage'));
const EventsPage = lazy(() => import('./pages/EventsPage'));
const CollegeBlockedPage = lazy(() => import('./pages/CollegeBlockedPage'));
const SettingsPage = lazy(() => import('./pages/SettingsPage'));
const AdminLoginPage = lazy(() => import('./pages/AdminLoginPage'));
const NotificationsPage = lazy(() => import('./pages/NotificationsPage'));
const FeedbackPage = lazy(() => import('./pages/FeedbackPage'));
const PrivacyPolicy = lazy(() => import('./pages/public/PrivacyPolicy'));
const TermsOfService = lazy(() => import('./pages/public/TermsOfService'));

// Layouts
const PlatformAdminLayout = lazy(() => import('./pages/platform-admin/Layout'));
const CollegeAdminLayout = lazy(() => import('./pages/college-panel/Layout'));
const ClubLayout = lazy(() => import('./pages/club/Layout'));
const StudentCoordinatorLayout = lazy(() => import('./pages/sc/Layout'));
const StudentLayout = lazy(() => import('./pages/student/Layout'));

// Platform Admin
const PlatformAdminDashboard = lazy(() => import('./pages/platform-admin/Dashboard'));
const PlatformAdminColleges = lazy(() => import('./pages/platform-admin/Colleges'));
const PlatformAdminUsers = lazy(() => import('./pages/platform-admin/Users'));

// College Admin
const CollegeAdminDashboard = lazy(() => import('./pages/college-panel/Dashboard'));
const CollegeAdminClubs = lazy(() => import('./pages/college-panel/Clubs'));
const CollegeAdminClubDetail = lazy(() => import('./pages/college-panel/ClubDetail'));
const CollegeAdminEvents = lazy(() => import('./pages/college-panel/Events'));
const CollegeProfile = lazy(() => import('./pages/college-panel/Profile'));
const CollegeAdminRegistrations = lazy(() => import('./pages/college-panel/Registrations'));

// Club Coordinator
const ClubDashboard = lazy(() => import('./pages/club/Dashboard'));
const ClubEvents = lazy(() => import('./pages/club/Events'));
const ClubRegistrations = lazy(() => import('./pages/club/Registrations'));

// Student Coordinator
const StudentCoordinatorDashboard = lazy(() => import('./pages/sc/Dashboard'));
const StudentCoordinatorEvents = lazy(() => import('./pages/sc/Events'));
const ManageEvent = lazy(() => import('./pages/sc/ManageEvent'));

// Student
const StudentEvents = lazy(() => import('./pages/student/Events'));
const StudentProfile = lazy(() => import('./pages/student/Profile'));
const StudentMyEvents = lazy(() => import('./pages/student/MyEvents'));
const MyTeams = lazy(() => import('./pages/student/MyTeams'));
const Invites = lazy(() => import('./pages/student/Invites'));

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


