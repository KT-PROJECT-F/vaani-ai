import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import axios from "axios";
import {
  createBooking,
  getProviderSlots,
} from "../api/client";
import type {
  BookingResponse,
  CreateBookingRequest,
} from "../api/types";

export function useBooking(providerId: number, enabled: boolean) {
  const queryClient = useQueryClient();

  const slotsQuery = useQuery({
    queryKey: ["provider-slots", providerId],
    queryFn: () => getProviderSlots(providerId),
    enabled,
  });

  const bookingMutation = useMutation({
    mutationFn: (request: CreateBookingRequest) =>
      createBooking(request),

    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ["provider-slots", providerId],
      });
    },

    onError: (error) => {
      if (
        axios.isAxiosError(error) &&
        error.response?.status === 409
      ) {
        queryClient.invalidateQueries({
          queryKey: ["provider-slots", providerId],
        });
      }
    },
  });

  const isSlotTaken =
    axios.isAxiosError(bookingMutation.error) &&
    bookingMutation.error.response?.status === 409;

  return {
    slots: slotsQuery.data ?? [],
    isLoadingSlots: slotsQuery.isLoading,
    slotsError: slotsQuery.isError,
    refetchSlots: slotsQuery.refetch,

    bookSlot: bookingMutation.mutate,
    isBooking: bookingMutation.isPending,
    booking: bookingMutation.data as BookingResponse | undefined,
    bookingError: bookingMutation.error,
    isSlotTaken,
    resetBooking: bookingMutation.reset,
  };
}