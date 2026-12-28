export interface AdminStats {
  totalRequests: number;
  bookings: number;
  emergencies: number;
  averageReplyTimeSeconds: number;
}

export interface CityRequest {
  city: string;
  requests: number;
}

export interface AdminRequestMetric {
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
  requestsByService: AdminRequestMetric[];
  languageMix: LanguageRequest[];
  requestsByHour: HourlyRequest[];
}

export const sampleData: AdminDashboardData = {
  stats: {
    totalRequests: 1250,
    bookings: 840,
    emergencies: 96,
    averageReplyTimeSeconds: 2.4,
  },

  requestsByCity: [
    { city: "Hyderabad", requests: 420 },
    { city: "Vijayawada", requests: 310 },
    { city: "Guntur", requests: 220 },
    { city: "Visakhapatnam", requests: 180 },
    { city: "Tirupati", requests: 120 },
  ],

  requestsByService: [
    { service: "plumber", requests: 220 },
    { service: "electrician", requests: 190 },
    { service: "water_tanker", requests: 100 },
    { service: "ac_repair", requests: 160 },
    { service: "carpenter", requests: 90 },
    { service: "house_cleaning", requests: 180 },
    { service: "pest_control", requests: 100 },
    { service: "appliance_repair", requests: 90 },
    { service: "ro_service", requests: 70 },
    { service: "painter", requests: 50 },
  ],

  languageMix: [
    { language: "te", requests: 520 },
    { language: "hi", requests: 310 },
    { language: "en", requests: 280 },
    { language: "mixed", requests: 140 },
  ],

  requestsByHour: [
    { hour: "6 AM", requests: 28 },
    { hour: "8 AM", requests: 81 },
    { hour: "10 AM", requests: 134 },
    { hour: "12 PM", requests: 166 },
    { hour: "2 PM", requests: 150 },
    { hour: "4 PM", requests: 203 },
    { hour: "6 PM", requests: 243 },
    { hour: "8 PM", requests: 176 },
    { hour: "10 PM", requests: 69 },
  ],
};


