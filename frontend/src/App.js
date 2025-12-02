import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  Bell,
  BookOpen,
  CalendarDays,
  CheckCircle2,
  Clock4,
  LogOut,
  MessageSquare,
  Moon,
  Send,
  Sparkles,
  Sun,
  UserPlus,
} from "lucide-react";
import "./App.css";

const API_BASE = process.env.REACT_APP_DERSTAKIP_API || "http://localhost:8000";
const defaultDateTime = () => {
  const d = new Date(Date.now() + 60 * 60 * 1000);
  return d.toISOString().slice(0, 16);
};
const defaultDateOnly = () => {
  const d = new Date();
  return d.toISOString().slice(0, 10);
};
const defaultTimeRange = () => {
  const d = new Date(Date.now() + 60 * 60 * 1000);
  const start = d.toISOString().slice(11, 16);
  const end = new Date(d.getTime() + 60 * 60 * 1000).toISOString().slice(11, 16);
  return { start, end };
};
const defaultEndDateTime = (startValue) => {
  const start = startValue ? new Date(startValue) : new Date();
  return new Date(start.getTime() + 60 * 60 * 1000).toISOString().slice(0, 16);
};

const statusLabels = {
  planned: "Aktif",
  ongoing: "Aktif",
  done: "Sonlandırıldı",
};

const requestStatusLabels = {
  pending: "Beklemede",
  approved: "Kabul edildi",
  rejected: "Reddedildi",
};

const formatDate = (value) => {
  if (!value) return "";
  return new Date(value).toLocaleString("tr-TR", {
    dateStyle: "medium",
    timeStyle: "short",
  });
};

const formatTimeRange = (start, end, startTimeStr, endTimeStr) => {
  if (startTimeStr) {
    const base = startTimeStr.slice(0, 5);
    const endBase = endTimeStr ? endTimeStr.slice(0, 5) : "";
    return endBase ? `${base} - ${endBase}` : base;
  }
  if (!start) return "";
  const startText = new Date(start).toLocaleTimeString("tr-TR", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
    timeZone: "Europe/Istanbul",
  });
  const endText = end
    ? new Date(end).toLocaleTimeString("tr-TR", {
        hour: "2-digit",
        minute: "2-digit",
        hour12: false,
        timeZone: "Europe/Istanbul",
      })
    : "";
  return endText ? `${startText} - ${endText}` : startText;
};

const dayLabels = {
  mon: "Pzt",
  tue: "Sal",
  wed: "Çar",
  thu: "Per",
  fri: "Cum",
  sat: "Cmt",
  sun: "Paz",
};

const dayOptions = [
  { key: "mon", label: "Pazartesi" },
  { key: "tue", label: "Salı" },
  { key: "wed", label: "Çarşamba" },
  { key: "thu", label: "Perşembe" },
  { key: "fri", label: "Cuma" },
  { key: "sat", label: "Cumartesi" },
  { key: "sun", label: "Pazar" },
];

const MessageContent = ({ content }) => {
  const parts = (content || "").split("\n");
  return (
    <div className="bubble-body">
      {parts.map((line, idx) => {
        const match = line.match(/!\[image\]\((.+)\)/i);
        if (match) {
          return (
            <div key={idx} className="image-line">
              <img src={match[1]} alt="paylaşılan görsel" />
            </div>
          );
        }
        return (
          <div key={idx} className="text-line">
            {line}
          </div>
        );
      })}
    </div>
  );
};

const SectionTitle = ({ icon: Icon, title, subtitle }) => (
  <div className="section-title">
    <div className="section-icon">
      <Icon size={18} />
    </div>
    <div>
      <div className="section-heading">{title}</div>
      {subtitle && <div className="section-sub">{subtitle}</div>}
    </div>
  </div>
);

const Pill = ({ children, tone = "info" }) => (
  <span className={`pill pill-${tone}`}>{children}</span>
);

const createEmptyLessonForm = () => {
  const start = defaultDateTime();
  const { start: start_time, end: end_time } = defaultTimeRange();
  return {
    title: "",
    description: "",
    scheduled_at: start,
    single_date: defaultDateOnly(),
    end_at: defaultEndDateTime(start),
    teacher_id: "",
    join_code: "",
    recurrence_type: "weekly",
    recurrence_days: ["mon"],
    recurrence_times: {
      mon: { start_time, end_time },
    },
    start_time,
    end_time,
  };
};

const LessonCard = ({
  lesson,
  onEnd,
  onJoin,
  userId,
  role,
  requestStatus,
}) => {
  const showControls = role === "teacher" || role === "admin";
  const canJoin = role === "student" && (!requestStatus || requestStatus === "rejected") && lesson.is_active;
  const timeRange = formatTimeRange(lesson.scheduled_at, lesson.end_at, lesson.start_time, lesson.end_time);
  const weeklyLabel =
    lesson.recurrence_type === "weekly" && lesson.recurrence_days?.length
      ? lesson.recurrence_days
          .map((d) => {
            const slot = lesson.recurrence_times?.[d];
            const tr = formatTimeRange(
              lesson.scheduled_at,
              lesson.end_at,
              slot?.start_time || lesson.start_time,
              slot?.end_time || lesson.end_time,
            );
            return `${dayLabels[d] || d} ${tr}`;
          })
          .join(" · ")
      : null;
  const recurrenceLabel =
    lesson.recurrence_type === "weekly" && weeklyLabel
      ? `Her ${weeklyLabel}`
      : timeRange;
  const dayLabel = lesson.scheduled_at
    ? new Date(lesson.scheduled_at).toLocaleDateString("tr-TR", {
        weekday: "long",
        day: "2-digit",
        month: "short",
      })
    : "";

  return (
    <div className="lesson-card">
      <div className="lesson-line">
        <div>
          <div className="lesson-title">{lesson.title}</div>
          <div className="lesson-meta">
            <CalendarDays size={14} />
            <span>
            {lesson.recurrence_type === "weekly" ? recurrenceLabel : `${dayLabel} · ${timeRange}`}
            </span>
            {lesson.join_code && <span className="join-code">Kod: {lesson.join_code}</span>}
          </div>
        </div>
        {showControls ? (
          <div className="lesson-actions">
            {lesson.is_active ? (
              <button className="ghost-btn small" onClick={() => onEnd(lesson.id)}>
                Dersi sonlandır
              </button>
            ) : (
              <>
                <Pill tone="error">Sonlandırıldı</Pill>
                {role === "admin" && (
                  <button className="ghost-btn small" onClick={() => onDelete(lesson.id)}>
                    Dersi sil
                  </button>
                )}
              </>
            )}
          </div>
        ) : (
          <Pill tone="info">
            {requestStatus ? requestStatusLabels[requestStatus] || requestStatus : "Başvuru yok"}
          </Pill>
        )}
      </div>
      {lesson.description && (
        <p className="lesson-desc">{lesson.description}</p>
      )}
      <div className="lesson-footer">
        <Pill tone={lesson.is_active ? "accent" : "error"}>
          {lesson.is_active ? "Aktif" : "Sonlandırıldı"}
        </Pill>
        {lesson.teacher_id === userId ? (
          <Pill>Rehber Öğretmen</Pill>
        ) : (
          <Pill>{lesson.teacher_name || "Öğretmen"}</Pill>
        )}
      </div>
      {canJoin && (
        <button className="primary-btn join-btn" onClick={() => onJoin(lesson.id)}>
          Katılmak istiyorum
        </button>
      )}
      {requestStatus === "pending" && (
        <div className="muted small-text">Talebin beklemede</div>
      )}
      {requestStatus === "approved" && (
        <div className="muted small-text">Kabul edildin</div>
      )}
      {requestStatus === "rejected" && (
        <div className="muted small-text">Talep reddedildi, yeniden deneyebilirsin</div>
      )}
    </div>
  );
};

function App() {
  const [authMode, setAuthMode] = useState("login");
  const [authForm, setAuthForm] = useState({
    name: "",
    email: "",
    password: "",
    confirmPassword: "",
    role: "student",
  });
  const [authError, setAuthError] = useState("");
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(localStorage.getItem("ders_token") || "");
  const [lessons, setLessons] = useState([]);
  const [teachers, setTeachers] = useState([]);
  const [announcements, setAnnouncements] = useState([]);
  const [messages, setMessages] = useState([]);
  const [selectedContact, setSelectedContact] = useState(null);
  const [teacherQuery, setTeacherQuery] = useState("");
  const [lessonQuery, setLessonQuery] = useState("");
  const [joinRequests, setJoinRequests] = useState([]);
  const [lessonForm, setLessonForm] = useState(createEmptyLessonForm);
  const [messageText, setMessageText] = useState("");
  const [chatImage, setChatImage] = useState(null);
  const [chatImagePreview, setChatImagePreview] = useState("");
  const [announcementForm, setAnnouncementForm] = useState({
    title: "",
    body: "",
  });
  const [joinCodeInput, setJoinCodeInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [botCheck, setBotCheck] = useState(false);
  const [resetForm, setResetForm] = useState({ email: "" });
  const [lessonStudents, setLessonStudents] = useState({});
  const [users, setUsers] = useState([]);
  const [teacherForm, setTeacherForm] = useState({
    name: "",
    email: "",
    password: "",
  });
  const [theme, setTheme] = useState(
    localStorage.getItem("ders_theme") || "dark",
  );
  const [activeSection, setActiveSection] = useState("dersler");
  const [menuOpen, setMenuOpen] = useState(false);
  const [toasts, setToasts] = useState([]);
  const [showLessonForm, setShowLessonForm] = useState(false);
  const seenMessagesRef = useRef(new Set());
  const messagesLoadedRef = useRef(false);

  const toggleTheme = () => {
    setTheme((prev) => (prev === "dark" ? "light" : "dark"));
  };

  const isInstructor = user?.role === "teacher" || user?.role === "admin";

  const toggleRecurrenceDay = (dayKey) => {
    setLessonForm((prev) => {
      const current = new Set(prev.recurrence_days || []);
      if (current.has(dayKey)) {
        current.delete(dayKey);
      } else {
        current.add(dayKey);
      }
      const nextDays = Array.from(current);
      const nextTimes = { ...(prev.recurrence_times || {}) };
      if (!nextTimes[dayKey]) {
        nextTimes[dayKey] = { start_time: prev.start_time, end_time: prev.end_time };
      }
      return { ...prev, recurrence_days: nextDays, recurrence_times: nextTimes };
    });
  };

  const pushToast = (message, tone = "info") => {
    const id = crypto.randomUUID();
    setToasts((prev) => [...prev, { id, message, tone }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3500);
  };

  const handleUnauthorized = () => {
    logout();
    pushToast("Oturum süresi doldu, lütfen yeniden giriş yap", "error");
  };

  useEffect(() => {
    const storedUser = localStorage.getItem("ders_user");
    if (token && storedUser) {
      const parsed = JSON.parse(storedUser);
      const role =
        parsed.role || (parsed.is_admin ? "teacher" : parsed.role || "student");
      setUser({ ...parsed, role });
    }
  }, [token]);

useEffect(() => {
  document.documentElement.setAttribute("data-theme", theme);
  localStorage.setItem("ders_theme", theme);
}, [theme]);

useEffect(() => {
  if (!user) return;
  messages.forEach((m) => {
    if (!seenMessagesRef.current.has(m.id) && m.from_user_id !== user.id) {
      if (messagesLoadedRef.current) {
        pushToast("Yeni mesajın var", "info");
      }
    }
    seenMessagesRef.current.add(m.id);
  });
  messagesLoadedRef.current = true;
}, [messages, user]);

  useEffect(() => {
    if (!user || !token) return;
    refreshAll();
  }, [user, token]);

  useEffect(() => {
    if (activeSection === "ogrenciler" && isInstructor) {
      fetchAllLessonStudents();
    }
  }, [activeSection, isInstructor, lessons]);

  useEffect(() => {
    if (activeSection === "sohbet" && isInstructor) {
      fetchAllLessonStudents();
    }
  }, [activeSection, isInstructor, lessons]);

  useEffect(() => {
    if (activeSection === "kullanicilar" && user?.role === "admin") {
      fetchUsers();
    }
  }, [activeSection, user]);

  useEffect(() => {
    if (isInstructor && teachers.length) {
      setLessonForm((prev) => ({ ...prev, teacher_id: prev.teacher_id || user?.id || teachers[0].id }));
    }
  }, [isInstructor, teachers, user]);

  useEffect(() => {
    if (!teachers.length || !lessons.length) return;
    setLessons((prev) =>
      prev.map((lesson) => ({
        ...lesson,
        teacher_name:
          teachers.find((t) => t.id === lesson.teacher_id)?.name ||
          lesson.teacher_name,
      })),
    );
  }, [teachers]);

  const teacherOptions = useMemo(() => {
    if (!isInstructor) return teachers;
    if (user?.role === "teacher" && user.id) {
      return [
        {
          id: user.id,
          name: user.username || user.name || "Ben",
          email: user.email,
        },
      ];
    }
    return [...teachers];
  }, [teachers, user, isInstructor]);

  const filteredTeachers = useMemo(
    () =>
      teacherOptions.filter((t) =>
        `${t.name} ${t.email}`.toLowerCase().includes(teacherQuery.toLowerCase()),
      ),
    [teacherOptions, teacherQuery],
  );

  const teacherContacts = useMemo(() => {
    if (!user || !isInstructor) return [];
    const map = new Map();
    joinRequests.forEach((req) => {
      map.set(req.user_id, {
        id: req.user_id,
        name: req.student_name || req.student_email || "Öğrenci",
        email: req.student_email,
      });
    });
    messages.forEach((msg) => {
      const otherId = msg.from_user_id === user.id ? msg.to_user_id : msg.from_user_id;
      if (!otherId) return;
      if (!map.has(otherId)) {
        map.set(otherId, { id: otherId, name: msg.from_user_name || "Kişi", email: msg.from_user_email });
      }
    });
    return Array.from(map.values());
  }, [joinRequests, messages, user]);

  const lessonStudentContacts = useMemo(() => {
    if (!isInstructor) return [];
    const map = new Map();
    Object.values(lessonStudents || {}).forEach((arr) => {
      (arr || []).forEach((st) => {
        if (!st?.user_id) return;
        if (!map.has(st.user_id)) {
          map.set(st.user_id, {
            id: st.user_id,
            name: st.name || "Öğrenci",
            email: st.email,
          });
        }
      });
    });
    return Array.from(map.values());
  }, [lessonStudents, isInstructor]);

  const contacts = useMemo(() => {
    if (!user) return [];
    const base = isInstructor ? lessonStudentContacts : filteredTeachers;
    return base.filter((c) =>
      `${c.name || ""} ${c.email || ""}`.toLowerCase().includes(teacherQuery.toLowerCase()),
    );
  }, [user, lessonStudentContacts, filteredTeachers, teacherQuery, isInstructor]);

  const filteredJoinRequests = useMemo(
    () => joinRequests.filter((req) => req.status === "pending"),
    [joinRequests],
  );

  useEffect(() => {
    if (!contacts.length) return;
    if (!selectedContact || !contacts.find((c) => c.id === selectedContact.id)) {
      setSelectedContact(contacts[0]);
    }
  }, [contacts, selectedContact]);

  const filteredLessons = useMemo(
    () =>
      lessons.filter((l) =>
        `${l.title} ${l.description || ""}`
          .toLowerCase()
          .includes(lessonQuery.toLowerCase()),
      ),
    [lessons, lessonQuery],
  );

  const lessonsForSchedule = useMemo(() => {
    if (!user) return [];
    const active = lessons.filter((l) => l.is_active !== false);
    if (isInstructor) return active;
    return active.filter((l) => l.request_status === "approved");
  }, [lessons, user, isInstructor]);

  const scheduleByDay = useMemo(() => {
    const buckets = {};
    lessonsForSchedule
      .filter((lesson) => lesson.recurrence_type !== "weekly")
      .forEach((lesson) => {
        if (!lesson.scheduled_at) return;
        const d = new Date(lesson.scheduled_at);
        const dayKey = d.toISOString().slice(0, 10);
        const label = d.toLocaleDateString("tr-TR", { weekday: "long", day: "2-digit", month: "short" });
        buckets[dayKey] = buckets[dayKey] || { label, items: [] };
        buckets[dayKey].items.push(lesson);
      });
    return Object.entries(buckets)
      .sort((a, b) => new Date(a[0]) - new Date(b[0]))
      .map(([, value]) => ({
        ...value,
        items: value.items.sort(
          (a, b) => new Date(a.scheduled_at) - new Date(b.scheduled_at),
        ),
      }));
  }, [lessonsForSchedule]);

  const weeklySchedule = useMemo(() => {
    const buckets = {};
    const order = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
    lessonsForSchedule
      .filter((lesson) => lesson.recurrence_type === "weekly")
    .forEach((lesson) => {
      (lesson.recurrence_days || []).forEach((day) => {
        buckets[day] = buckets[day] || { label: dayLabels[day] || day, items: [] };
        buckets[day].items.push(lesson);
      });
    });
  return order
      .filter((d) => buckets[d])
      .map((d) => ({
        key: d,
        label: buckets[d].label,
        items: buckets[d].items,
      }));
  }, [lessonsForSchedule]);

  useEffect(() => {
    if (user && selectedContact) {
      fetchMessages(selectedContact.id);
    }
  }, [selectedContact, user]);

  useEffect(() => {
    if (!selectedContact) return;
    const id = setInterval(() => fetchMessages(selectedContact.id), 8000);
    return () => clearInterval(id);
  }, [selectedContact]);

  const authHeaders = useMemo(
    () => ({
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
    }),
    [token],
  );

  const refreshAll = async () => {
    await Promise.all([
      fetchTeachers(),
      fetchLessons(),
      fetchAnnouncements(),
      fetchJoinRequests(),
    ]);
  };

  const handleAuthSubmit = async (e) => {
    e.preventDefault();
    setAuthError("");
    setLoading(true);
    if (authMode === "register" && authForm.password !== authForm.confirmPassword) {
      setAuthError("Şifreler aynı olmalı");
      setLoading(false);
      return;
    }
    try {
      const endpoint =
        authMode === "login" ? "/api/auth/login" : "/api/auth/register";
      const payload =
        authMode === "login"
          ? {
              email: authForm.email,
              email_or_username: authForm.email, // iki API şemasına da uyum için
              password: authForm.password,
              bot_check: botCheck,
            }
          : {
              username: authForm.email.split("@")[0],
              name: authForm.name || authForm.email.split("@")[0],
              email: authForm.email,
              password: authForm.password,
              university: "Üniversite",
              faculty: "Fakülte",
              department: "Bölüm",
              isYKSStudent: true,
              role: "student",
              bot_check: botCheck,
            };
      const res = await fetch(`${API_BASE}${endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || "İşlem başarısız");
      }
      const roleFromApi = data.user.role || (data.user.is_admin ? "teacher" : "");
      const role = roleFromApi || authForm.role || "student";
      const userWithRole = { ...data.user, role };
      setToken(data.access_token);
      setUser(userWithRole);
      localStorage.setItem("ders_token", data.access_token);
      localStorage.setItem("ders_user", JSON.stringify(userWithRole));
      setAuthForm({
        name: "",
        email: "",
        password: "",
        confirmPassword: "",
        role: "student",
      });
    } catch (err) {
      setAuthError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const logout = () => {
    setUser(null);
    setToken("");
    localStorage.removeItem("ders_token");
    localStorage.removeItem("ders_user");
  };

  const fetchTeachers = async () => {
    const res = await fetch(`${API_BASE}/api/teachers`);
    if (!res.ok) return;
    const data = await res.json();
    setTeachers(data.teachers);
  };

  const fetchLessons = async () => {
    if (!token) return;
    const res = await fetch(`${API_BASE}/api/lessons`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (res.status === 401) {
      handleUnauthorized();
      return;
    }
    if (!res.ok) return;
    const data = await res.json();
    setLessons(
      data.lessons.map((lesson) => ({
        ...lesson,
        recurrence_days: lesson.recurrence_days || [],
        recurrence_times: lesson.recurrence_times || {},
        is_active: lesson.is_active !== false,
        teacher_name:
          teachers.find((t) => t.id === lesson.teacher_id)?.name ||
          "Öğretmen",
      })),
    );
  };

  const fetchAnnouncements = async () => {
    const res = await fetch(`${API_BASE}/api/announcements`);
    if (res.status === 401) {
      handleUnauthorized();
      return;
    }
    if (!res.ok) return;
    const data = await res.json();
    setAnnouncements(data.announcements);
  };

  const fetchJoinRequests = async () => {
    if (!token || !isInstructor) return;
    const res = await fetch(`${API_BASE}/api/lesson-requests`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (res.status === 401) {
      handleUnauthorized();
      return;
    }
    if (!res.ok) return;
    const data = await res.json();
    setJoinRequests(data.requests);
  };

  const fetchLessonStudents = async (lessonId) => {
    if (!token) return;
    const res = await fetch(`${API_BASE}/api/lessons/${lessonId}/students`, {
      headers: authHeaders,
    });
    if (res.status === 401) {
      handleUnauthorized();
      return;
    }
    if (!res.ok) return;
    const data = await res.json();
    setLessonStudents((prev) => ({ ...prev, [lessonId]: data.students || [] }));
  };

  const fetchAllLessonStudents = async () => {
    if (!isInstructor) return;
    await Promise.all(
      lessons
        .filter((l) => l.is_active !== false)
        .map((l) => fetchLessonStudents(l.id)),
    );
  };

  const fetchUsers = async () => {
    if (!token || user?.role !== "admin") return;
    const res = await fetch(`${API_BASE}/api/admin/users`, { headers: authHeaders });
    if (res.status === 401) {
      handleUnauthorized();
      return;
    }
    if (!res.ok) return;
    const data = await res.json();
    setUsers(data.users || []);
  };

  const fetchMessages = async (contactId) => {
    if (!token || !contactId) return;
    const res = await fetch(
      `${API_BASE}/api/messages?with_user=${contactId}`,
      { headers: { Authorization: `Bearer ${token}` } },
    );
    if (res.status === 401) {
      handleUnauthorized();
      return;
    }
    if (!res.ok) return;
    const data = await res.json();
    setMessages(data.messages);
  };

  const handleDeleteLesson = async (lessonId) => {
    const res = await fetch(`${API_BASE}/api/lessons/${lessonId}`, {
      method: "DELETE",
      headers: authHeaders,
    });
    if (res.status === 401) {
      handleUnauthorized();
      return;
    }
    const data = await res.json();
    if (!res.ok) {
      pushToast(data.detail || "Silinemedi", "error");
      return;
    }
    setLessons((prev) => prev.filter((l) => l.id !== lessonId));
    pushToast("Ders silindi", "info");
  };

  const handleRemoveStudent = async (lessonId, studentId) => {
    const res = await fetch(`${API_BASE}/api/lessons/${lessonId}/students/${studentId}/remove`, {
      method: "POST",
      headers: authHeaders,
    });
    if (res.status === 401) {
      handleUnauthorized();
      return;
    }
    const data = await res.json();
    if (!res.ok) {
      pushToast(data.detail || "Öğrenci kaldırılamadı", "error");
      return;
    }
    pushToast("Öğrenci dersten kaldırıldı", "info");
    fetchLessonStudents(lessonId);
    fetchJoinRequests();
  };

  const handleMessageStudent = (student) => {
    if (!student) return;
    setTeacherQuery(student.name || student.email || "");
    setSelectedContact({
      id: student.user_id,
      name: student.name,
      email: student.email,
    });
    setActiveSection("sohbet");
  };

  const handleCreateLesson = async (e) => {
    e.preventDefault();
    if (!lessonForm.title) return;
    if (!isInstructor) return;
    const teacherId =
      user.role === "teacher"
        ? user.id
        : lessonForm.teacher_id || teachers[0]?.id || user.id || "";
    if (!teacherId) {
      setAuthError("Öğretmen seçmek gerekiyor");
      return;
    }
    if (lessonForm.recurrence_type === "weekly" && !lessonForm.recurrence_days?.length) {
      pushToast("En az bir gün seçmelisin", "error");
      return;
    }
    if (lessonForm.recurrence_type === "weekly") {
      for (const d of lessonForm.recurrence_days) {
        const slot = lessonForm.recurrence_times?.[d];
        if (!slot?.start_time || !slot?.end_time) {
          pushToast("Her seçilen gün için saat aralığı gir", "error");
          return;
        }
      }
    }
    if (lessonForm.recurrence_type === "single" && (!lessonForm.start_time || !lessonForm.end_time)) {
      pushToast("Başlangıç ve bitiş saati gerekli", "error");
      return;
    }
    if (lessonForm.recurrence_type === "single" && !lessonForm.single_date) {
      pushToast("Ders günü seçmelisin", "error");
      return;
    }
    let baseStartTime = lessonForm.start_time;
    let baseEndTime = lessonForm.end_time;
    if (lessonForm.recurrence_type === "weekly" && lessonForm.recurrence_days.length) {
      const firstDay = lessonForm.recurrence_days[0];
      baseStartTime = lessonForm.recurrence_times?.[firstDay]?.start_time || baseStartTime;
      baseEndTime = lessonForm.recurrence_times?.[firstDay]?.end_time || baseEndTime;
    }
    const scheduledAt =
      lessonForm.recurrence_type === "single"
        ? `${lessonForm.single_date}T${lessonForm.start_time}`
        : undefined;
    const payload = {
      ...lessonForm,
      teacher_id: teacherId,
      recurrence_type: lessonForm.recurrence_type,
      start_time: baseStartTime,
      end_time: baseEndTime,
      scheduled_at: scheduledAt,
    };
    const res = await fetch(`${API_BASE}/api/lessons`, {
      method: "POST",
      headers: authHeaders,
      body: JSON.stringify(payload),
    });
    if (res.status === 401) {
      handleUnauthorized();
      return;
    }
    const data = await res.json();
    if (!res.ok) {
      setAuthError(data.detail || "Ders eklenemedi");
      pushToast(data.detail || "Ders eklenemedi", "error");
      return;
    }
    setLessons((prev) => [...prev, data]);
    setLessonForm((prev) => {
      const next = createEmptyLessonForm();
      return { ...next, teacher_id: prev.teacher_id || next.teacher_id };
    });
    pushToast("Ders kaydedildi", "success");
  };

  const handleCreateTeacherAdmin = async (e) => {
    e.preventDefault();
    if (!teacherForm.name || !teacherForm.email || !teacherForm.password) return;
    const res = await fetch(`${API_BASE}/api/admin/teachers`, {
      method: "POST",
      headers: authHeaders,
      body: JSON.stringify({
        name: teacherForm.name,
        email: teacherForm.email,
        password: teacherForm.password,
        role: "teacher",
      }),
    });
    const data = await res.json();
    if (res.status === 401) {
      handleUnauthorized();
      return;
    }
    if (!res.ok) {
      pushToast(data.detail || "Öğretmen eklenemedi", "error");
      return;
    }
    pushToast("Öğretmen eklendi", "success");
    setTeacherForm({ name: "", email: "", password: "" });
    fetchTeachers();
  };

  const handleDeleteUser = async (userId) => {
    const res = await fetch(`${API_BASE}/api/admin/users/${userId}`, {
      method: "DELETE",
      headers: authHeaders,
    });
    if (res.status === 401) {
      handleUnauthorized();
      return;
    }
    const data = await res.json();
    if (!res.ok) {
      pushToast(data.detail || "Silme başarısız", "error");
      return;
    }
    setUsers((prev) => prev.filter((u) => u.id !== userId));
    pushToast("Hesap kapatıldı", "info");
  };

  // Doğrulama akışı kaldırıldı

  // Şifre sıfırlama devre dışı

  const handleEndLesson = async (lessonId) => {
    const res = await fetch(`${API_BASE}/api/lessons/${lessonId}/end`, {
      method: "POST",
      headers: authHeaders,
    });
    if (!res.ok) return;
    const data = await res.json();
    setLessons((prev) => prev.map((l) => (l.id === lessonId ? data : l)));
    pushToast("Ders sonlandırıldı", "info");
  };

  const handleJoinRequest = async (lessonId) => {
    const res = await fetch(`${API_BASE}/api/lessons/${lessonId}/request`, {
      method: "POST",
      headers: authHeaders,
    });
    const data = await res.json();
    if (!res.ok) return;
    pushToast("Katılım isteği gönderildi", "info");
    setLessons((prev) =>
      prev.map((l) =>
        l.id === lessonId ? { ...l, request_status: data.status } : l,
      ),
    );
  };

  const handleJoinByCode = async (e) => {
    e.preventDefault();
    if (!joinCodeInput.trim()) return;
    const code = joinCodeInput.trim().toUpperCase();
    const res = await fetch(`${API_BASE}/api/lessons/${code}/request`, {
      method: "POST",
      headers: authHeaders,
    });
    const data = await res.json();
    if (!res.ok) {
      alert(data.detail || "Katılım isteği gönderilemedi");
      return;
    }
    setJoinCodeInput("");
    await fetchLessons();
  };

  const handleJoinDecision = async (lessonId, studentId, status) => {
    const res = await fetch(
      `${API_BASE}/api/lessons/${lessonId}/requests/${studentId}`,
      {
        method: "PATCH",
        headers: authHeaders,
        body: JSON.stringify({ status }),
      },
    );
    const data = await res.json();
    if (!res.ok) return;
    setJoinRequests((prev) =>
      prev.map((req) =>
        req.lesson_id === lessonId && req.user_id === studentId
          ? { ...req, status: data.status }
          : req,
      ),
    );
  };

  const toDataUrl = (file) =>
    new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = reject;
      reader.readAsDataURL(file);
    });

  const handleSendMessage = async (e) => {
    e.preventDefault();
    if (!messageText.trim() && !chatImage) return;
    if (!selectedContact) {
      pushToast("Önce kişi seç", "error");
      return;
    }
    let content = messageText.trim();
    if (chatImage) {
      try {
        const dataUrl = chatImagePreview || (await toDataUrl(chatImage));
        content = content ? `${content}\n![image](${dataUrl})` : `![image](${dataUrl})`;
      } catch (err) {
        pushToast("Görsel okunamadı", "error");
        return;
      }
    }
    const res = await fetch(`${API_BASE}/api/messages`, {
      method: "POST",
      headers: authHeaders,
      body: JSON.stringify({
        to_user_id: selectedContact.id,
        content,
      }),
    });
    const data = await res.json();
    if (!res.ok) return;
    pushToast("Mesaj gönderildi", "success");
    setMessages((prev) => [...prev, data]);
    setMessageText("");
    setChatImage(null);
    setChatImagePreview("");
  };

  const handleCreateAnnouncement = async (e) => {
    e.preventDefault();
    const res = await fetch(`${API_BASE}/api/announcements`, {
      method: "POST",
      headers: authHeaders,
      body: JSON.stringify(announcementForm),
    });
    const data = await res.json();
    if (!res.ok) return;
    setAnnouncements((prev) => [data, ...prev]);
    setAnnouncementForm({ title: "", body: "" });
    pushToast("Duyuru paylaşıldı", "success");
  };

  const handleSendQuestion = async (e) => {
    e.preventDefault();
    // Eskiden ayrı soru formu vardı; sohbet/soru birleşti.
  };

  const stats = useMemo(() => {
    const active = lessons.filter((l) => l.is_active !== false).length;
    const weekly = lessons.filter((l) => l.recurrence_type === "weekly" && l.is_active !== false).length;
    const ended = lessons.filter((l) => l.is_active === false).length;
    const upcoming = lessons
      .filter((l) => l.recurrence_type !== "weekly" && new Date(l.scheduled_at) > new Date() && l.is_active !== false)
      .sort((a, b) => new Date(a.scheduled_at) - new Date(b.scheduled_at))[0];
    return { active, weekly, ended, upcoming };
  }, [lessons]);

  if (!user) {
    return (
      <div className="auth-shell">
        <div className="auth-hero">
          <Pill tone="accent">Ders Takip · Beta</Pill>
          <h1>
            Programını yönet, hocanla yazış, yoklamayı kaçırma.
          </h1>
          <p>
            Öğrenci ve öğretmenler için hafif bir ders takip paneli. Planını
            kaydet, hocadan duyuru al ve tek ekrandan sohbet et.
          </p>
          <div className="hero-grid">
            <div className="hero-card">
              <div className="hero-icon">
                <CalendarDays size={18} />
              </div>
              <div>
                <div className="hero-title">Akıllı takvim</div>
                <div className="hero-desc">
                  Saat kaçta hangi dersin var, tek bakışta gör.
                </div>
              </div>
            </div>
            <div className="hero-card">
              <div className="hero-icon">
                <MessageSquare size={18} />
              </div>
              <div>
                <div className="hero-title">Mesajlaşma</div>
                <div className="hero-desc">
                  Hocaya anında mesaj gönder, cevapları takip et.
                </div>
              </div>
            </div>
            <div className="hero-card">
              <div className="hero-icon">
                <Bell size={18} />
              </div>
              <div>
                <div className="hero-title">Duyurular</div>
                <div className="hero-desc">
                  Sınav ve ödev hatırlatmaları kaçmasın.
                </div>
              </div>
            </div>
          </div>
          <div className="seed-note">
            Demo öğretmen hazır: <code>ogretmen@demo.com</code> /{" "}
            <code>hocam123</code>
          </div>
        </div>
        <div className="auth-card">
          <div className="tab-switch">
            <button
              className={authMode === "login" ? "active" : ""}
              onClick={() => setAuthMode("login")}
            >
              Giriş Yap
            </button>
            <button
              className={authMode === "register" ? "active" : ""}
              onClick={() => setAuthMode("register")}
            >
              Kayıt Ol
            </button>
          </div>
          {authError && <div className="error-banner">{authError}</div>}
          <form className="auth-form" onSubmit={handleAuthSubmit}>
            {authMode === "register" && (
              <div className="field">
                <label>Ad Soyad</label>
                <input
                  value={authForm.name}
                  onChange={(e) =>
                    setAuthForm({ ...authForm, name: e.target.value })
                  }
                  required
                  placeholder="Ayşe Yılmaz"
                />
              </div>
            )}
            <div className="field">
              <label>E-posta</label>
              <input
                type="email"
                value={authForm.email}
                onChange={(e) =>
                  setAuthForm({ ...authForm, email: e.target.value })
                }
                required
                placeholder="ornek@gmail.com"
              />
            </div>
            <div className="field">
              <label>Şifre</label>
              <input
                type="password"
                value={authForm.password}
                onChange={(e) =>
                  setAuthForm({ ...authForm, password: e.target.value })
                }
                required
                placeholder="••••••••"
              />
            </div>
            {authMode === "register" && (
              <div className="field">
                <label>Şifre (tekrar)</label>
                <input
                  type="password"
                  value={authForm.confirmPassword}
                  onChange={(e) =>
                    setAuthForm({ ...authForm, confirmPassword: e.target.value })
                  }
                  required
                  placeholder="••••••••"
                />
              </div>
            )}
            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={botCheck}
                onChange={(e) => setBotCheck(e.target.checked)}
              />
              <span>Ben robot değilim</span>
            </label>
            <button type="submit" className="primary-btn" disabled={loading}>
              {loading
                ? "İşleniyor..."
                : authMode === "login"
                  ? "Giriş yap"
                  : "Hesap oluştur"}
            </button>
          </form>
          {/* Doğrulama / şifre reset akışları kaldırıldı */}
        </div>
      </div>
    );
  }

  return (
    <div className="app-shell">
      <header className="app-header">
        <div>
          <div className="eyebrow">Ders Takip Paneli</div>
          <h2>
            Merhaba, {user.username || user.name || "Kullanıcı"}{" "}
            <span className="spark">
              <Sparkles size={16} />
            </span>
          </h2>
          <p>
            {isInstructor
              ? "Duyurularını paylaş, öğrencilerinle konuş."
              : "Derslerini planla, hocanla irtibatta kal."}
          </p>
        </div>
        <div className="header-actions">
          <Pill tone="accent">
            {user.role === "admin" ? "Admin" : user.role === "teacher" ? "Öğretmen" : "Öğrenci"}
          </Pill>
          <button className="ghost-btn" onClick={toggleTheme}>
            {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
            {theme === "dark" ? "Açık mod" : "Koyu mod"}
          </button>
          <button className="ghost-btn" onClick={logout}>
            <LogOut size={16} />
            Çıkış
          </button>
        </div>
      </header>

      <div className="grid-3">
        <div className="stat-card">
          <div className="stat-icon">
            <BookOpen size={18} />
          </div>
          <div>
            <div className="stat-value">{stats.active}</div>
            <div className="stat-label">Aktif ders</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-icon">
            <Clock4 size={18} />
          </div>
          <div>
            <div className="stat-value">{stats.weekly}</div>
            <div className="stat-label">Haftalık ders</div>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-icon">
            <CheckCircle2 size={18} />
          </div>
          <div>
            <div className="stat-value">{stats.ended}</div>
            <div className="stat-label">Sonlandırıldı</div>
          </div>
        </div>
      </div>

      {stats.upcoming && (
        <div className="banner">
          <div>
            <div className="banner-eyebrow">Sıradaki ders</div>
            <div className="banner-title">{stats.upcoming.title}</div>
            <div className="banner-desc">
              {formatDate(stats.upcoming.scheduled_at)} ·{" "}
              {stats.upcoming.join_code ? `Kod: ${stats.upcoming.join_code}` : "Aktif"}
            </div>
          </div>
        </div>
      )}

      <div className="top-tabs">
        <button className="hamburger" onClick={() => setMenuOpen((o) => !o)}>
          ☰
        </button>
        <div className={`tab-buttons ${menuOpen ? "open" : ""}`}>
          {[
            { key: "dersler", label: "Dersler" },
            { key: "sohbet", label: "Sohbet & Soru" },
            { key: "program", label: "Program" },
            { key: "duyuru", label: "Duyurular" },
            ...(user.role === "teacher"
              ? [
                  { key: "ogrenciler", label: "Öğrenciler" },
                  {
                    key: "istek",
                    label: "Katılım İstekleri",
                    badge: filteredJoinRequests.length || null,
                  },
                ]
              : []),
            ...(user.role === "admin"
              ? [
                  {
                    key: "istek",
                    label: "Katılım İstekleri",
                    badge: filteredJoinRequests.length || null,
                  },
                  { key: "kullanicilar", label: "Kullanıcılar" },
                  { key: "ogretmenler", label: "Öğretmenler" },
                ]
              : []),
          ].map((tab) => (
            <button
              key={tab.key}
              className={activeSection === tab.key ? "tab-btn active" : "tab-btn"}
              onClick={() => {
                setActiveSection(tab.key);
                setMenuOpen(false);
              }}
            >
              {tab.label}
              {tab.badge ? <span className="tab-badge">{tab.badge}</span> : null}
            </button>
          ))}
        </div>
      </div>

      <div className="tab-panel">
        {activeSection === "dersler" && (
          <div className="stack">
            {user.role === "student" && (
              <div className="card">
                <SectionTitle
                  icon={BookOpen}
                  title="Koda göre katıl"
                  subtitle="Hocanın paylaştığı 6 haneli kodu yaz"
                />
                <form className="code-join" onSubmit={handleJoinByCode}>
                  <input
                    value={joinCodeInput}
                    onChange={(e) => setJoinCodeInput(e.target.value)}
                    placeholder="Ders kodu (ABC123)"
                  />
                  <button className="ghost-btn" type="submit">
                    Koda göre katıl
                  </button>
                </form>
                <div className="muted small-text">
                  Kod yoksa hocandan iste veya duyuruları kontrol et.
                </div>
              </div>
            )}
            <div className="card">
              <div className="card-head">
                <SectionTitle
                  icon={BookOpen}
                  title={isInstructor ? "Derslerim" : "Dersler"}
                  subtitle="Planla, katıl, kodla paylaş"
                />
                {isInstructor && (
                  <button
                    type="button"
                    className="primary-btn small"
                    onClick={() => setShowLessonForm((prev) => !prev)}
                  >
                    <UserPlus size={16} />
                    {showLessonForm ? "Formu gizle" : "Dersi oluştur"}
                  </button>
                )}
              </div>
              {isInstructor && showLessonForm && (
                <>
                  <form className="stack" onSubmit={handleCreateLesson}>
                    <div className="field-grid">
                      {lessonForm.recurrence_type === "single" && (
                        <div className="field">
                          <label>Ders günü</label>
                          <input
                            type="date"
                            value={lessonForm.single_date}
                            onChange={(e) =>
                              setLessonForm((prev) => ({
                                ...prev,
                                single_date: e.target.value,
                              }))
                            }
                            required
                          />
                        </div>
                      )}
                      <div className="field">
                        <label>Ders başlığı</label>
                        <input
                          value={lessonForm.title}
                          onChange={(e) =>
                            setLessonForm({ ...lessonForm, title: e.target.value })
                          }
                          required
                          placeholder="Analiz 101"
                        />
                      </div>
                      {lessonForm.recurrence_type === "single" && (
                        <>
                          <div className="field">
                            <label>Başlangıç saati</label>
                            <input
                              type="time"
                              value={lessonForm.start_time}
                              onChange={(e) =>
                                setLessonForm((prev) => ({
                                  ...prev,
                                  start_time: e.target.value,
                                }))
                              }
                              required
                            />
                          </div>
                          <div className="field">
                            <label>Bitiş saati</label>
                            <input
                              type="time"
                              value={lessonForm.end_time}
                              onChange={(e) =>
                                setLessonForm((prev) => ({
                                  ...prev,
                                  end_time: e.target.value,
                                }))
                              }
                              required
                            />
                          </div>
                        </>
                      )}
                    </div>
                    <div className="field">
                      <label>Tekrarlama</label>
                      <div className="chip-row">
                        <button
                          type="button"
                          className={lessonForm.recurrence_type === "single" ? "chip active" : "chip"}
                          onClick={() =>
                            setLessonForm((prev) => ({
                              ...prev,
                              recurrence_type: "single",
                              recurrence_days: [],
                            }))
                          }
                        >
                          Tek seferlik
                        </button>
                        <button
                          type="button"
                          className={lessonForm.recurrence_type === "weekly" ? "chip active" : "chip"}
                          onClick={() =>
                            setLessonForm((prev) => ({
                              ...prev,
                              recurrence_type: "weekly",
                              recurrence_days: prev.recurrence_days?.length ? prev.recurrence_days : ["mon"],
                            }))
                          }
                        >
                          Haftalık
                        </button>
                      </div>
                      {lessonForm.recurrence_type === "weekly" && (
                        <div className="day-grid">
                          {dayOptions.map((day) => (
                            <div key={day.key} className="day-slot">
                              <button
                                type="button"
                                className={
                                  lessonForm.recurrence_days?.includes(day.key)
                                    ? "day-chip selected"
                                    : "day-chip"
                                }
                                onClick={() => toggleRecurrenceDay(day.key)}
                              >
                                {day.label}
                              </button>
                              {lessonForm.recurrence_days?.includes(day.key) && (
                                <div className="time-pair">
                                  <input
                                    type="time"
                                    value={lessonForm.recurrence_times?.[day.key]?.start_time || ""}
                                    onChange={(e) =>
                                      setLessonForm((prev) => ({
                                        ...prev,
                                        recurrence_times: {
                                          ...(prev.recurrence_times || {}),
                                          [day.key]: {
                                            start_time: e.target.value,
                                            end_time: prev.recurrence_times?.[day.key]?.end_time || prev.end_time,
                                          },
                                        },
                                      }))
                                    }
                                  />
                                  <input
                                    type="time"
                                    value={lessonForm.recurrence_times?.[day.key]?.end_time || ""}
                                    onChange={(e) =>
                                      setLessonForm((prev) => ({
                                        ...prev,
                                        recurrence_times: {
                                          ...(prev.recurrence_times || {}),
                                          [day.key]: {
                                            start_time: prev.recurrence_times?.[day.key]?.start_time || prev.start_time,
                                            end_time: e.target.value,
                                          },
                                        },
                                      }))
                                    }
                                  />
                                </div>
                              )}
                            </div>
                          ))}
                          {lessonForm.recurrence_days?.length === 0 && (
                            <div className="muted small-text">En az bir gün seç</div>
                          )}
                        </div>
                      )}
                    </div>
                    <div className="field-grid">
                      {user.role === "teacher" ? (
                        <div className="field">
                          <label>Öğretmen</label>
                          <div className="pill">{user.username || user.name || "Öğretmen"}</div>
                        </div>
                      ) : (
                        <div className="field">
                          <label>Öğretmen</label>
                          <select
                            value={lessonForm.teacher_id}
                            onChange={(e) =>
                              setLessonForm({
                                ...lessonForm,
                                teacher_id: e.target.value,
                              })
                            }
                          >
                            {filteredTeachers.map((t) => (
                              <option key={t.id} value={t.id}>
                                {t.name}
                              </option>
                            ))}
                          </select>
                        </div>
                      )}
                      <div className="field">
                        <label>Ders kodu (opsiyonel)</label>
                        <input
                          value={lessonForm.join_code}
                          onChange={(e) =>
                            setLessonForm({ ...lessonForm, join_code: e.target.value.toUpperCase() })
                          }
                          placeholder="ABC123"
                        />
                      </div>
                    </div>
                    <div className="field">
                      <label>Açıklama</label>
                      <textarea
                        value={lessonForm.description}
                        onChange={(e) =>
                          setLessonForm({
                            ...lessonForm,
                            description: e.target.value,
                          })
                        }
                        placeholder="Konu, oda linki, hatırlatmalar..."
                        rows={2}
                      />
                    </div>
                    <button type="submit" className="primary-btn">
                      <UserPlus size={16} />
                      Dersi kaydet
                    </button>
                  </form>
                  <div className="divider" />
                </>
              )}
              <div className="stack">
                {filteredLessons.length === 0 && (
                  <div className="empty">Aramaya uyan ders bulunamadı.</div>
                )}
                {filteredLessons.map((lesson) => (
                  <LessonCard
                    key={lesson.id}
                    lesson={lesson}
                    userId={user.id}
                    onEnd={handleEndLesson}
                    onDelete={handleDeleteLesson}
                    onJoin={handleJoinRequest}
                    role={user.role}
                    requestStatus={lesson.request_status}
                  />
                ))}
              </div>
            </div>
          </div>
        )}

        {activeSection === "program" && (
          <div className="card">
            <SectionTitle
              icon={CalendarDays}
              title="Program"
              subtitle="Onaylı veya senin derslerin"
            />
            {weeklySchedule.length === 0 && scheduleByDay.length === 0 && (
              <div className="empty">Programda ders yok.</div>
            )}
            {weeklySchedule.length > 0 && (
              <div className="schedule-table">
                {weeklySchedule.map((bucket) => (
                  <div key={bucket.key} className="schedule-day">
                    <div className="schedule-day-header">Her {bucket.label}</div>
                        {bucket.items.map((lesson) => (
                          <div key={`${bucket.key}-${lesson.id}`} className="schedule-row">
                            <div className="schedule-time">
                              {formatTimeRange(
                                lesson.scheduled_at,
                                lesson.end_at,
                                lesson.recurrence_times?.[bucket.key]?.start_time || lesson.start_time,
                                lesson.recurrence_times?.[bucket.key]?.end_time || lesson.end_time,
                              )}
                            </div>
                            <div className="schedule-info">
                              <div className="schedule-title">{lesson.title}</div>
                              <div className="schedule-meta">
                                {lesson.teacher_name || "Öğretmen"} · Kod: {lesson.join_code}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                ))}
              </div>
            )}
            {scheduleByDay.length > 0 && (
              <div className="schedule-table">
                {scheduleByDay.map((bucket) => (
                  <div key={bucket.label} className="schedule-day">
                    <div className="schedule-day-header">{bucket.label}</div>
                    {bucket.items.map((lesson) => (
                      <div key={lesson.id} className="schedule-row">
                        <div className="schedule-time">
                          {formatTimeRange(
                            lesson.scheduled_at,
                            lesson.end_at,
                            lesson.recurrence_times?.[bucket.key]?.start_time || lesson.start_time,
                            lesson.recurrence_times?.[bucket.key]?.end_time || lesson.end_time,
                          )}
                        </div>
                        <div className="schedule-info">
                          <div className="schedule-title">{lesson.title}</div>
                          <div className="schedule-meta">
                            {lesson.teacher_name || "Öğretmen"} · Kod: {lesson.join_code}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {activeSection === "sohbet" && (
          <div className="card chat-panel">
            <SectionTitle
              icon={MessageSquare}
              title="Mesaj & Soru"
              subtitle="DM tarzı sohbet, görsel ekleyerek yaz"
            />
            <div className="chat-layout">
              <div className="chat-sidebar">
                <div className="chat-sidebar-head">
                  <div className="chat-sub">
                    {isInstructor ? "Öğrenciler" : "Öğretmenler"}
                  </div>
                  <button className="ghost-btn small" onClick={() => fetchMessages(selectedContact?.id)}>
                    Yenile
                  </button>
                </div>
                <input
                  className="chat-search"
                  value={teacherQuery}
                  onChange={(e) => setTeacherQuery(e.target.value)}
                  placeholder={isInstructor ? "Öğrenci ara" : "Öğretmen ara"}
                />
                <div className="chat-contact-list">
                  {contacts.map((t) => (
                    <button
                      key={t.id}
                      className={
                        selectedContact?.id === t.id ? "contact-row active" : "contact-row"
                      }
                      onClick={() => setSelectedContact(t)}
                    >
                      <div className="contact-name">{t.name || "Kişi"}</div>
                      <div className="contact-meta">{t.email}</div>
                    </button>
                  ))}
                  {contacts.length === 0 && <div className="empty">Kişi yok</div>}
                </div>
              </div>
              <div className="chat-main">
                <div className="chat-top">
                  <div>
                    <div className="chat-title">{selectedContact?.name || "Kişi seç"}</div>
                    <div className="chat-meta">{selectedContact?.email || "Henüz kişi seçilmedi"}</div>
                  </div>
                </div>
                <div className="chat-box tall">
                  {messages.length === 0 ? (
                    <div className="empty">İlk mesajı sen gönder.</div>
                  ) : (
                    messages.map((msg) => (
                      <div
                        key={msg.id}
                        className={`bubble ${msg.from_user_id === user.id ? "me" : "them"}`}
                      >
                        <MessageContent content={msg.content} />
                        <div className="bubble-meta">{formatDate(msg.created_at)}</div>
                      </div>
                    ))
                  )}
                </div>
                <form className="stack chat-input-vertical" onSubmit={handleSendMessage}>
                  <textarea
                    value={messageText}
                    onChange={(e) => setMessageText(e.target.value)}
                    placeholder="Mesaj veya soru yaz..."
                    rows={3}
                  />
                  <div className="chat-actions">
                    <label className="file-btn">
                      Görsel ekle
                      <input
                        type="file"
                        accept="image/*"
                        onChange={(e) => {
                          const file = e.target.files?.[0];
                          if (!file) return;
                          setChatImage(file);
                          const reader = new FileReader();
                          reader.onload = () => setChatImagePreview(reader.result);
                          reader.readAsDataURL(file);
                        }}
                      />
                    </label>
                    {chatImagePreview && (
                      <div className="image-preview">
                        <img src={chatImagePreview} alt="Önizleme" />
                        <button type="button" onClick={() => { setChatImage(null); setChatImagePreview(""); }}>
                          Kaldır
                        </button>
                      </div>
                    )}
                    <button className="primary-btn" type="submit">
                      <Send size={16} />
                      Gönder
                    </button>
                  </div>
                </form>
              </div>
            </div>
          </div>
        )}

        {activeSection === "ogrenciler" && user.role === "teacher" && (
          <div className="card">
            <SectionTitle
              icon={BookOpen}
              title="Öğrenciler"
              subtitle="Derslerine kabul edilen öğrenciler"
            />
            <div className="stack">
              {lessons.filter((l) => l.is_active !== false).length === 0 && (
                <div className="empty">Aktif ders bulunamadı.</div>
              )}
              {lessons
                .filter((lesson) => lesson.is_active !== false)
                .map((lesson) => {
                  const students = lessonStudents[lesson.id] || [];
                  return (
                <div key={lesson.id} className="lesson-card">
                  <div className="lesson-line">
                    <div>
                      <div className="lesson-title">{lesson.title}</div>
                      <div className="lesson-meta">
                        <CalendarDays size={14} />
                        <span>{lesson.recurrence_type === "weekly" ? "Haftalık" : "Tek seferlik"}</span>
                      </div>
                    </div>
                    <button className="ghost-btn small" onClick={() => fetchLessonStudents(lesson.id)}>
                      Yenile
                    </button>
                  </div>
                  <div className="stack">
                    {students.length === 0 && <div className="empty">Onaylı öğrenci yok.</div>}
                    {students.map((st) => (
                      <div key={st.user_id} className="request-row">
                        <div>
                          <div className="request-title">{st.name || "Öğrenci"}</div>
                          <div className="request-meta">{st.email}</div>
                        </div>
                        <div className="request-actions">
                          <button className="ghost-btn small" onClick={() => handleMessageStudent(st)}>
                            Mesaj gönder
                          </button>
                          <button className="ghost-btn small" onClick={() => handleRemoveStudent(lesson.id, st.user_id)}>
                            Dersten kaldır
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
                  );
                })}
            </div>
          </div>
        )}

        {activeSection === "duyuru" && (
          <div className="card">
            <SectionTitle
              icon={Bell}
              title="Duyurular"
              subtitle="Ödev, sınav ve hatırlatmalar"
            />
            {isInstructor && (
              <form className="stack" onSubmit={handleCreateAnnouncement}>
                <div className="field">
                  <label>Başlık</label>
                  <input
                    value={announcementForm.title}
                    onChange={(e) =>
                      setAnnouncementForm({
                        ...announcementForm,
                        title: e.target.value,
                      })
                    }
                    required
                  />
                </div>
                <div className="field">
                  <label>İçerik</label>
                  <textarea
                    value={announcementForm.body}
                    onChange={(e) =>
                      setAnnouncementForm({
                        ...announcementForm,
                        body: e.target.value,
                      })
                    }
                    rows={2}
                    required
                  />
                </div>
                <button className="ghost-btn" type="submit">
                  Gönder
                </button>
              </form>
            )}
            <div className="stack">
              {announcements.length === 0 && (
                <div className="empty">Duyuru yok.</div>
              )}
            {announcements.map((ann) => (
              <div key={ann.id} className="announcement">
                <div className="announcement-head">
                  <div className="announcement-title">{ann.title}</div>
                  <div className="announcement-date">
                    {ann.teacher_name ? `${ann.teacher_name} · ` : ""}
                    {formatDate(ann.created_at)}
                  </div>
                </div>
                <p>{ann.body}</p>
              </div>
            ))}
            </div>
          </div>
        )}

        {activeSection === "istek" && isInstructor && (
          <div className="card">
            <SectionTitle
              icon={UserPlus}
              title="Katılım istekleri"
              subtitle="Öğrencilerden gelen ders katılım talepleri"
            />
            <div className="stack">
              {filteredJoinRequests.length === 0 && (
                <div className="empty">Henüz talep yok.</div>
              )}
              {filteredJoinRequests.map((req) => (
                <div key={req.id} className="request-row">
                  <div>
                    <div className="request-title">{req.student_name}</div>
                    <div className="request-meta">
                      {req.student_email} · {req.lesson_title}
                    </div>
                    <Pill tone="info">
                      {requestStatusLabels[req.status] || req.status}
                    </Pill>
                  </div>
                  {req.status === "pending" && (
                    <div className="request-actions">
                      <button
                        className="ghost-btn"
                        onClick={() =>
                          handleJoinDecision(
                            req.lesson_id,
                            req.user_id,
                            "rejected",
                          )
                        }
                      >
                        Reddet
                      </button>
                      <button
                        className="primary-btn"
                        onClick={() =>
                          handleJoinDecision(
                            req.lesson_id,
                            req.user_id,
                            "approved",
                          )
                        }
                      >
                        Kabul et
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {activeSection === "kullanicilar" && user.role === "admin" && (
          <div className="card">
            <SectionTitle
              icon={BookOpen}
              title="Kullanıcılar"
              subtitle="Tüm kayıtlı hesaplar"
            />
            <div className="stack">
              {users.length === 0 && <div className="empty">Kayıtlı kullanıcı yok.</div>}
              {users.map((u) => (
                <div key={u.id} className="request-row">
                  <div>
                    <div className="request-title">{u.name || "Kullanıcı"}</div>
                    <div className="request-meta">
                      {u.email} · {u.role}
                    </div>
                  </div>
                  {u.role !== "admin" && (
                    <button className="ghost-btn small" onClick={() => handleDeleteUser(u.id)}>
                      Hesabı kapat
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {activeSection === "ogretmenler" && user.role === "admin" && (
          <div className="card">
            <SectionTitle
              icon={BookOpen}
              title="Öğretmenler"
              subtitle="Mevcut öğretmenler ve ekleme"
            />
            <form className="stack" onSubmit={handleCreateTeacherAdmin}>
              <div className="field-grid">
                <div className="field">
                  <label>Ad Soyad</label>
                  <input
                    value={teacherForm.name}
                    onChange={(e) => setTeacherForm({ ...teacherForm, name: e.target.value })}
                    required
                    placeholder="Örn: Yeni Öğretmen"
                  />
                </div>
                <div className="field">
                  <label>E-posta</label>
                  <input
                    value={teacherForm.email}
                    onChange={(e) => setTeacherForm({ ...teacherForm, email: e.target.value })}
                    required
                    placeholder="ogretmen@ornek.com"
                  />
                </div>
                <div className="field">
                  <label>Şifre</label>
                  <input
                    type="password"
                    value={teacherForm.password}
                    onChange={(e) => setTeacherForm({ ...teacherForm, password: e.target.value })}
                    required
                  />
                </div>
              </div>
              <button className="primary-btn" type="submit">
                Öğretmen ekle
              </button>
            </form>
            <div className="divider" />
            <div className="stack">
              {teachers.length === 0 && <div className="empty">Öğretmen bulunamadı.</div>}
              {teachers.map((t) => (
                <div key={t.id} className="request-row">
                  <div>
                    <div className="request-title">{t.name || "Öğretmen"}</div>
                    <div className="request-meta">{t.email}</div>
                  </div>
                  <Pill tone="info">Öğretmen</Pill>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      <div className="toast-stack">
        {toasts.map((t) => (
          <div key={t.id} className={`toast toast-${t.tone}`}>
            {t.message}
          </div>
        ))}
      </div>
    </div>
  );
}

export default App;
