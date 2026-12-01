import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Bell, LogOut, Menu, Plus, Search } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";

export function Topbar({ onMenuClick }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [searchTerm, setSearchTerm] = useState("");
  const [unreadCount, setUnreadCount] = useState(0);
  const isHospital = user?.role === "hospital";

  useEffect(() => {
    if (isHospital) return;
    const refreshNotifications = () => {
      api
        .get("/notifications")
        .then((res) => setUnreadCount(res.unread_count || 0))
        .catch(() => {});
    };
    refreshNotifications();
    const intervalId = window.setInterval(refreshNotifications, 30000);
    return () => window.clearInterval(intervalId);
  }, [isHospital]);

  const handleSearch = (e) => {
    e.preventDefault();
    if (searchTerm.trim()) {
      navigate(`/leads?search=${encodeURIComponent(searchTerm.trim())}`);
    }
  };

  return (
    <header className="sticky top-0 z-20 bg-white border-b border-slate-200 px-4 lg:px-6 py-3 flex items-center justify-between gap-4">
      <div className="flex items-center gap-3 flex-1">
        <button
          onClick={onMenuClick}
          className="lg:hidden p-2 rounded-lg text-slate-600 hover:bg-slate-100"
        >
          <Menu className="w-5 h-5" />
        </button>

        {!isHospital && <form onSubmit={handleSearch} className="relative max-w-md w-full hidden sm:block">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search doctors, hospitals, contacts, or products..."
            className="w-full pl-9 pr-4 py-1.5 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-teal-500"
          />
        </form>}
      </div>

      <div className="flex items-center gap-3">
        {!isHospital && <button
          onClick={() => navigate("/leads/new")}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-teal-600 hover:bg-teal-700 text-white text-sm font-medium rounded-lg shadow-sm transition-colors"
        >
          <Plus className="w-4 h-4" />
          <span className="hidden sm:inline">Add Lead</span>
        </button>}

        {!isHospital && <button
          onClick={() => navigate("/notifications")}
          className="relative p-2 rounded-lg text-slate-600 hover:bg-slate-100"
          title="Notifications"
        >
          <Bell className="w-5 h-5" />
          {unreadCount > 0 && (
            <span className="absolute -top-0.5 -right-0.5 min-w-[18px] h-[18px] px-1 rounded-full bg-red-500 text-white text-[10px] font-bold flex items-center justify-center">
              {unreadCount}
            </span>
          )}
        </button>}

        <div className="hidden md:flex items-center gap-2 pl-2 border-l border-slate-200">
          <span className="px-2.5 py-1 rounded-full text-xs font-medium bg-navy-50 text-navy-800 capitalize">
            {user?.role === "rep" ? "Sales Rep" : user?.role === "hospital" ? "Hospital" : user?.role}
          </span>
          <button
            onClick={() => {
              logout();
              navigate("/login");
            }}
            className="p-2 rounded-lg text-slate-500 hover:text-red-600 hover:bg-red-50"
            title="Sign out"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </div>
    </header>
  );
}
