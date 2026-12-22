export interface AdminStats {
  totalRequests: number;
  bookings: number;
  emergencies: number;
  averageReplyTime: number;
}

export interface CityRequest {
  city: string;
  requests: number;
}

export interface ServiceRequest {
  service: string;
  requests: number;
}

export interface LanguageRequest {
  language: "te" | "hi" | "en" | "mixed";
  requests: number;
}

export interface HourlyRequest {
  hour: string;
  requests: number;
}

export interface AdminDashboardData {
  stats: AdminStats;
  requestsByCity: CityRequest[];
  requestsByService: ServiceRequest[];
  languageMix: LanguageRequest[];
  requestsByHour: HourlyRequest[];
}

export const sampleData: AdminDashboardData = {
  stats: {
    totalRequests: 1250,
    bookings: 840,
    emergencies: 96,
    averageReplyTime: 2.4,
  },

  requestsByCity: [
    { city: "Hyderabad", requests: 420 },
    { city: "Bengaluru", requests: 310 },
    { city: "Chennai", requests: 220 },
    { city: "Vijayawada", requests: 180 },
    { city: "Pileru", requests: 120 },
  ],

  requestsByService: [
    { service: "Plumbing", requests: 350 },
    { service: "Electrical", requests: 290 },
    { service: "Cleaning", requests: 240 },
    { service: "AC Repair", requests: 210 },
    { service: "Other", requests: 160 },
  ],

  languageMix: [
    { language: "te", requests: 520 },
    { language: "hi", requests: 310 },
    { language: "en", requests: 280 },
    { language: "mixed", requests: 140 },
  ],

  requestsByHour: [
    { hour: "6 AM", requests: 12 },
    { hour: "8 AM", requests: 35 },
    { hour: "10 AM", requests: 58 },
    { hour: "12 PM", requests: 72 },
    { hour: "2 PM", requests: 65 },
    { hour: "4 PM", requests: 88 },
    { hour: "6 PM", requests: 105 },
    { hour: "8 PM", requests: 76 },
    { hour: "10 PM", requests: 30 },
  ],
};
