import React from "react";
import {
  BarChart3,
  Info,
  LayoutDashboard,
  MessageSquareText,
  Settings,
  Sparkles,
  Users,
} from "lucide-react";
import { OrbitArcMenu } from "./OrbitArcMenu";

/**
 * WorkspaceCurvedHero powered by the reusable 220-degree OrbitArcMenu.
 * Connects directly to all existing SmartKhata navigation handlers.
 */
export function WorkspaceCurvedHero({
  activeTab = "home",
  onSelectTab,
  onOpenChatHistory,
}) {
  const navItems = [
    {
      id: "home",
      label: "Dashboard",
      icon: LayoutDashboard,
      action: () => onSelectTab("home"),
    },
    {
      id: "customers",
      label: "Customers",
      icon: Users,
      action: () => onSelectTab("customers"),
    },
    {
      id: "ledgers",
      label: "Analytics",
      icon: BarChart3,
      action: () => onSelectTab("ledgers"),
    },
    ...(onOpenChatHistory
      ? [
          {
            id: "chat-history",
            label: "History",
            icon: MessageSquareText,
            action: () => onOpenChatHistory(),
          },
        ]
      : []),
    {
      id: "settings",
      label: "Settings",
      icon: Settings,
      action: () => onSelectTab("settings"),
    },
    {
      id: "profile",
      label: "About",
      icon: Info,
      action: () => onSelectTab("profile"),
    },
  ];

  return (
    <OrbitArcMenu
      triggerLabel="Workspace Explorer"
      hubTitle="SMART"
      items={navItems}
      activeId={activeTab}
      radius={126}
      arcDegrees={225}
      startAngleDeg={-202}
      triggerIcon={Sparkles}
    />
  );
}
