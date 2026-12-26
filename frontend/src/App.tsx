import { PracticeSession } from "./lib/conversation";
import { useMinimal } from "./lib/presentation";
import { AnimatePresence, motion } from "framer-motion";
import { lazy, Suspense, useEffect, useLayoutEffect, type ReactNode } from "react";
import { useLocation, useNavigate, useRoutes } from "react-router-dom";
import { readStartParam } from "./api";
import { BottomNav } from "./components/Shell";
import { OPEN_IN_BOT } from "./api";
import { useMotionPreference } from "./lib/motion";
import { connectMusic, setMusicScene } from "./lib/music";
import { useApp } from "./state";

const AdaptiveScreen = lazy(() => import("./screens/AdaptiveScreen"));
const MapScreen = lazy(() => import("./screens/MapScreen").then((m) => ({ default: m.MapScreen })));
const Onboarding = lazy(() => import("./screens/Onboarding").then((m) => ({ default: m.Onboarding })));
const ChatScreen = lazy(() => import("./screens/ChatScreen").then((m) => ({ default: m.ChatScreen })));
const LeaderboardScreen = lazy(() => import("./screens/LeaderboardScreen").then((m) => ({ default: m.LeaderboardScreen })));
const PremiumScreen = lazy(() => import("./screens/PremiumScreen").then((m) => ({ default: m.PremiumScreen })));
const ProfileScreen = lazy(() => import("./screens/ProfileScreen").then((m) => ({ default: m.ProfileScreen })));
const QuestsScreen = lazy(() => import("./screens/QuestsScreen").then((m) => ({ default: m.QuestsScreen })));
const ReferralsScreen = lazy(() => import("./screens/ReferralsScreen").then((m) => ({ default: m.ReferralsScreen })));
const SettingsScreen = lazy(() => import("./screens/SettingsScreen").then((m) => ({ default: m.SettingsScreen })));
const StoryScreen = lazy(() => import("./screens/StoryScreen").then((m) => ({ default: m.StoryScreen })));
const TrialScreen = lazy(() => import("./screens/TrialScreen").then((m) => ({ default: m.TrialScreen })));
const PrivacyPage = lazy(() => import("./screens/LegalScreen").then((m) => ({ default: m.PrivacyPage })));
const TermsPage = lazy(() => import("./screens/LegalScreen").then((m) => ({ default: m.TermsPage })));
const PricingPage = lazy(() => import("./screens/LegalScreen").then((m) => ({ default: m.PricingPage })));
const AdminScreen = lazy(() => import("./screens/AdminScreen").then((m) => ({ default: m.AdminScreen })));
const ShopScreen = lazy(() => import("./screens/ShopScreen").then((m) => ({ default: m.ShopScreen })));
const CallScreen = lazy(() => import("./screens/CallScreen").then((m) => ({ default: m.CallScreen })));
const DailyScreen = lazy(() => import("./screens/DailyScreen").then((m) => ({ default: m.DailyScreen })));
const TripScreen = lazy(() => import("./screens/TripScreen").then(m=>({default:m.TripScreen})));
const JournalScreen = lazy(() => import("./screens/JournalScreen").then(m=>({default:m.JournalScreen})));
const WordsScreen = lazy(() => import("./screens/WordsScreen").then((m) => ({ default: m.WordsScreen })));
const LeagueScreen = lazy(() => import("./screens/LeagueScreen").then((m) => ({ default: m.LeagueScreen })));
const DuelScreen = lazy(() => import("./screens/DuelScreen").then((m) => ({ default: m.DuelScreen })));
const ChestScreen = lazy(() => import("./screens/ChestScreen").then((m) => ({ default: m.ChestScreen })));
const CertificateScreen = lazy(() => import("./screens/CertificateScreen").then((m) => ({ default: m.CertificateScreen })));
const CreatorScreen = lazy(() => import("./screens/CreatorScreen").then((m) => ({ default: m.CreatorScreen })));
const GamesScreen = lazy(() => import("./screens/GamesScreen").then((m) => ({ default: m.GamesScreen })));
const PetScreen = lazy(() => import("./screens/PetScreen").then((m) => ({ default: m.PetScreen })));
const RescueScreen = lazy(() => import("./screens/RescueScreen").then((m) => ({ default: m.RescueScreen })));
const MistakesScreen = lazy(() => import("./screens/FeatureScreens").then((m) => ({ default: m.MistakesScreen })));
const PostcardScreen = lazy(() => import("./screens/FeatureScreens").then((m) => ({ default: m.PostcardScreen })));
const GiftScreen = lazy(() => import("./screens/FeatureScreens").then((m) => ({ default: m.GiftScreen })));
const SubscriptionScreen = lazy(() => import("./screens/FeatureScreens").then((m) => ({ default: m.SubscriptionScreen })));
const CertVerify = lazy(() => import("./screens/CertVerifyScreen").then(m => ({ default: m.CertVerifyScreen })));
const PartnersPage = lazy(() => import("./screens/PartnersPage").then((m) => ({ default: m.PartnersPage })));

export function App() {
  const { ready, error, user, boot, toast } = useApp();
  const location = useLocation();
  const minimal = useMinimal();
  const { reduced } = useMotionPreference();
  const navigate = useNavigate();
  useEffect(connectMusic, []);
  useLayoutEffect(() => { window.scrollTo(0, 0); }, [location.pathname]);
  useLayoutEffect(() => {
    setMusicScene(ready && user?.onboarded ? location.pathname : "");
  }, [location.pathname, ready, user?.onboarded]);
  const hideNav = /^\/(trial|story|premium|friends|settings|board|admin|daily|call|journal|trip|words|subscription|pet|postcard|gift|mistakes|rescue)/.test(location.pathname);

  useEffect(() => {
    const start = readStartParam();
    if (start === "subscription") navigate("/subscription");
    else if (start.startsWith("gift_")) navigate(`/gift/${start.slice(5)}`);
  }, [navigate]);

  const element = useRoutes([
    { path: "/", element: <MapScreen /> },
    { path: "/quests", element: <QuestsScreen /> },
    { path: "/chat", element: <ChatScreen /> },
    { path: "/profile", element: <ProfileScreen /> },
    { path: "/trial/:id", element: <TrialScreen /> },
    { path: "/story/:id", element: <StoryScreen /> },
    { path: "/premium", element: <PremiumScreen /> },
    { path: "/friends", element: <ReferralsScreen /> },
    { path: "/settings", element: <SettingsScreen /> },
    { path: "/board", element: <LeaderboardScreen /> },
    { path: "/admin", element: <AdminScreen /> },
    { path: "/shop", element: <ShopScreen /> },
    { path: "/call", element: <CallScreen /> },
    { path: "/daily", element: <DailyScreen /> },
    { path: "/trip", element: <TripScreen /> },
    { path: "/journal", element: <JournalScreen /> },
    { path: "/words", element: <WordsScreen /> },
    { path: "/league", element: <LeagueScreen /> },
    { path: "/duel", element: <DuelScreen /> },
    { path: "/chest", element: <ChestScreen /> },
    { path: "/adaptive", element: <AdaptiveScreen /> },
    { path: "/certificate", element: <CertificateScreen /> },
    { path: "/creator", element: <CreatorScreen /> },
    { path: "/games", element: <GamesScreen /> },
    { path: "/pet", element: <PetScreen /> },
    { path: "/rescue", element: <RescueScreen /> },
    { path: "/mistakes", element: <MistakesScreen /> },
    { path: "/postcard/:city", element: <PostcardScreen /> },
    { path: "/gift/:code", element: <GiftScreen /> },
    { path: "/gift", element: <GiftScreen /> },
    { path: "/subscription", element: <SubscriptionScreen /> },
  ]);

  if (location.pathname === "/support") {
    window.location.replace("https://t.me/vraelstudio");
    return null;
  }
  if (location.pathname.startsWith("/cert/")) {
    return <Suspense fallback={<Splash label="Проверяем грамоту…" />}><CertVerify /></Suspense>;
  }
  if (location.pathname === "/partners" || location.pathname.startsWith("/partners/")) {
    return (
      <Suspense fallback={<Splash label="Открываем кабинет…" />}>
        <PartnersPage />
      </Suspense>
    );
  }
  if (location.pathname === "/privacy" || location.pathname === "/terms" || location.pathname === "/pricing" || location.pathname === "/tariffs") {
    const Page = location.pathname === "/privacy" ? PrivacyPage : location.pathname === "/terms" ? TermsPage : PricingPage;
    return (
      <Suspense fallback={<Splash label="Открываем…" />}>
        <Page />
      </Suspense>
    );
  }

  if (location.pathname.startsWith("/admin")) {
    if (!ready) return <Splash label="Открываем панель…" />;
    return (
      <div className="admin-app mx-auto min-h-dvh max-w-[480px] bg-[#07110c] text-[#f3f6ee]">
        <Suspense fallback={<Splash label="Открываем панель…" />}>
          <AdminScreen />
        </Suspense>
        <AnimatePresence>
          {toast && (
            <motion.div
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              role="status"
              className="fixed inset-x-6 bottom-24 z-50 rounded-2xl bg-[#102117] px-4 py-3 text-center text-sm text-[#f3f6ee]"
            >
              {toast}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    );
  }

  if (!ready) return <Splash label="Собираем карту…" />;
  if (!user && error) {
    return (
      <Splash label={error || OPEN_IN_BOT}>
        <button className="gold-btn mt-4 h-11 px-6" onClick={() => void boot()}>Ещё раз</button>
      </Splash>
    );
  }
  const guestSignIn = Boolean(user?.is_guest && ["/premium", "/gift"].includes(location.pathname) && location.search === "?signin=1");
  if (guestSignIn || !user || !user.onboarded) {
    return (
      <Suspense fallback={<Splash label="Собираем карту…" />}>
        <div className={`night mx-auto min-h-dvh max-w-[480px] ${minimal ? "minimal" : ""}`}><Onboarding guestSignIn={guestSignIn} />
          {toast && <div role="status" className="fixed inset-x-4 bottom-6 z-50 mx-auto max-w-sm rounded-xl bg-ink p-3 text-center text-cream">{toast}</div>}
        </div>
      </Suspense>
    );
  }

  return (
    <div className={`night mx-auto min-h-dvh max-w-[480px] overflow-x-hidden bg-ink ${minimal ? "minimal" : ""} ${reduced ? "less-motion" : ""} ${user.kids_mode ? "kids" : ""}`}>
      <PracticeSession key={user.id + "/" + user.language}>
        <motion.div
          key={location.pathname}
          initial={reduced || minimal ? false : { opacity: 0.6 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.14, ease: "easeOut" }}
        >
          <Suspense fallback={<Splash label="Открываем…" />}>{element}</Suspense>
        </motion.div>
        {!hideNav && <BottomNav />}
      </PracticeSession>
      <AnimatePresence>
        {toast && (
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            role="status"
            aria-live="polite"
            className={`flat-card pointer-events-none fixed inset-x-6 z-[70] mx-auto max-w-sm px-4 py-3 text-center text-sm font-bold leading-snug ${hideNav ? "top-[max(14px,env(safe-area-inset-top))]" : "bottom-24"}`}
          >
            {toast}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function Splash({ label, children }: { label: string; children?: ReactNode }) {
  return (
    <div className="night relative grid min-h-dvh place-items-center px-6 text-center">
      <div className="relative z-10">
        <div className="font-display text-5xl font-extrabold text-cream">Yappo</div>
        <p className="mt-2 text-lg font-bold text-cream/75">{label}</p>
        {children}
      </div>
    </div>
  );
}
