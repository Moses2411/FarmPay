<script setup>
import { ref, computed, onMounted } from 'vue';
import { useAuthStore } from '../../stores/auth';
import { useRouter } from 'vue-router';
import api from '@/api/api';
import {
  PlusCircle, Package,
  Wallet, History, ShoppingBag,
  ShieldAlert, TrendingUp, CheckCircle2,
  Clock, ChevronRight, AlertTriangle
} from 'lucide-vue-next';

import AddProductModal from '../../components/farmer/AddProductModal.vue';
import FarmAnalytics from '@/components/analytics/FarmAnalytics.vue';
import WeatherWidget from '@/components/analytics/WeatherWidget.vue';

const auth = useAuthStore();
const router = useRouter();
const selectedPeriod = ref('7d');

const userName = computed(() => auth.user?.fullName || 'Farmer');
const isVerified = computed(() => auth.user?.isVerified || false);

const stats = ref([
  { label: 'Total Sales', value: '₦0', icon: Wallet, color: 'text-blue-400' },
  { label: 'Active Listings', value: '0', icon: Package, color: 'text-[#5cb83a]' },
  { label: 'Pending Delivery', value: '0', icon: Clock, color: 'text-amber-500' },
  { label: 'Trust Rating', value: '100%', icon: TrendingUp, color: 'text-purple-400' },
]);

const recentOrders = ref([]);
const productsWithIssues = ref([]);
const isAddModalOpen = ref(false);

const fetchFarmerData = async () => {
  try {
    const [orders, products] = await Promise.all([
      api.get('/orders/farmer-orders'),
      api.get('/products/my-products'),
    ]);

    const ordersArray = Array.isArray(orders) ? orders : [];
    const productsArray = Array.isArray(products) ? products : [];

    recentOrders.value = ordersArray.slice(0, 5).map(order => ({
      id: order.id || order.order_id,
      buyer: order.buyer_name,
      price: `₦${(order.total_amount || 0).toLocaleString()}`,
      status: order.status,
      produce: order.items?.[0]?.product_name || order.items?.[0]?.product?.name || 'Farm Produce'
    }));

    const totalRevenue = ordersArray.reduce((sum, o) => sum + (o.total_amount || 0), 0);
    stats.value[0].value = `₦${totalRevenue.toLocaleString()}`;

    const activeListings = productsArray.filter(p => p.is_approved).length;
    stats.value[1].value = activeListings.toString();

    const pendingCount = ordersArray.filter(o => o.status === 'pending' || o.status === 'paid').length;
    stats.value[2].value = pendingCount.toString();

    const totalOrders = ordersArray.length;
    const completedOrders = ordersArray.filter(o => o.status === 'completed').length;
    const trustRating = totalOrders === 0 ? 100 : Math.round((completedOrders / totalOrders) * 100);
    stats.value[3].value = `${trustRating}%`;

    productsWithIssues.value = productsArray.filter(
      p => p.images?.[0]?.scan_result?.disease_detected
    );

  } catch (err) {
    console.warn("Farmer data fetch failed:", err);
  }
};

const refreshData = () => fetchFarmerData();

onMounted(fetchFarmerData);
</script>

<template>
  <div class="p-8 space-y-8">
    <div v-if="!isVerified" class="bg-[#e6a817]/10 border border-[#e6a817]/20 p-6 rounded-2xl flex items-center justify-between">
      <div class="flex gap-4">
        <div class="w-12 h-12 bg-[#e6a817]/20 rounded-xl flex items-center justify-center text-[#e6a817]">
          <ShieldAlert :size="24" />
        </div>
        <div>
          <h3 class="font-bold text-[#e6a817]">Account Pending Verification</h3>
          <p class="text-sm text-[#e6a817]/60">You must complete NIN/BVN verification before listing products.</p>
        </div>
      </div>
      <router-link to="/complete-profile" class="bg-[#e6a817] text-black px-6 py-2.5 rounded-lg font-bold text-sm hover:bg-[#ffbc26] transition-all">
        Complete Now
      </router-link>
    </div>

    <!-- Disease Alerts -->
    <div v-if="productsWithIssues.length > 0" class="bg-red-500/5 border border-red-500/20 p-6 rounded-2xl">
      <div class="flex items-center gap-3 mb-4">
        <AlertTriangle class="text-red-400" :size="20" />
        <h3 class="font-bold text-red-400">Disease Alerts</h3>
        <span class="text-[10px] text-red-400/60 font-bold">({{ productsWithIssues.length }} product{{ productsWithIssues.length > 1 ? 's' : '' }})</span>
      </div>
      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        <div v-for="p in productsWithIssues" :key="p.id" class="bg-white/5 border border-white/10 rounded-xl p-4">
          <div class="flex gap-3">
            <img :src="p.images?.[0]?.image_url" class="w-14 h-14 rounded-lg object-cover shrink-0" />
            <div class="min-w-0">
              <p class="font-bold text-white text-sm truncate">{{ p.name }}</p>
              <p class="text-xs text-red-400 mt-0.5">{{ p.images[0].scan_result.disease_name }}</p>
              <p v-if="p.images[0].scan_result.treatment" class="text-[10px] text-white/40 mt-1 leading-relaxed line-clamp-2">
                {{ p.images[0].scan_result.treatment }}
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
      <div v-for="s in stats" :key="s.label" class="bg-white/5 border border-white/10 p-6 rounded-2xl">
        <div class="flex justify-between items-start mb-4">
          <div class="p-2 bg-white/5 rounded-lg" :class="s.color">
            <component :is="s.icon" :size="20" />
          </div>
          <span class="text-[10px] text-white/20 font-bold uppercase tracking-wider">Live</span>
        </div>
        <p class="text-white/40 text-xs font-bold uppercase tracking-widest mb-1">{{ s.label }}</p>
        <p class="text-2xl font-serif">{{ s.value }}</p>
      </div>
    </div>

    <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <div class="lg:col-span-2">
        <FarmAnalytics :period="selectedPeriod" @period-change="p => selectedPeriod = p" />
      </div>
      <div>
        <WeatherWidget location="Kaduna" />
      </div>
    </div>

    <div class="grid grid-cols-1 lg:grid-cols-3 gap-8">
      <div class="lg:col-span-2 bg-white/5 border border-white/10 rounded-3xl overflow-hidden">
        <div class="p-6 border-b border-white/5 flex justify-between items-center">
          <h3 class="font-serif text-lg">Recent Sales</h3>
          <router-link to="/farmer/history" class="text-[10px] uppercase font-bold text-[#5cb83a] hover:underline">View All</router-link>
        </div>
        <div class="overflow-x-auto">
          <table class="w-full text-left">
            <thead class="text-[10px] uppercase text-white/20 font-bold border-b border-white/5">
              <tr>
                <th class="px-6 py-4">Buyer</th>
                <th class="px-6 py-4">Produce</th>
                <th class="px-6 py-4">Amount</th>
                <th class="px-6 py-4">Status</th>
                <th class="px-6 py-4 text-right">Action</th>
              </tr>
            </thead>
            <tbody class="text-sm">
              <tr v-for="order in recentOrders" :key="order.id" class="border-b border-white/5 hover:bg-white/5 transition-colors">
                <td class="px-6 py-4">
                  <p class="font-bold text-white/80">{{ order.buyer }}</p>
                  <p class="text-[10px] font-mono text-white/20">#{{ order.id.slice(-6) }}</p>
                </td>
                <td class="px-6 py-4 font-medium">{{ order.produce }}</td>
                <td class="px-6 py-4 text-[#5cb83a] font-bold">{{ order.price }}</td>
                <td class="px-6 py-4">
                  <span class="px-2 py-1 rounded-md text-[9px] font-bold uppercase tracking-tighter"
                    :class="order.status === 'completed' ? 'bg-[#5cb83a]/10 text-[#5cb83a]' : 'bg-amber-500/10 text-amber-500'">
                    {{ order.status }}
                  </span>
                </td>
                <td class="px-6 py-4 text-right">
                  <button class="p-2 hover:bg-white/10 rounded-lg transition-all cursor-pointer">
                    <ChevronRight :size="16" />
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div class="bg-[#2d7a18]/10 border border-[#2d7a18]/30 rounded-3xl p-8 flex flex-col justify-between relative overflow-hidden group">
        <div class="absolute top-0 right-0 p-8 text-[#5cb83a]/20 group-hover:scale-110 transition-transform">
          <PlusCircle :size="120" />
        </div>
        <div class="relative z-10">
          <h3 class="text-2xl font-serif mb-4">Ready to sell<br/> your harvest?</h3>
          <p class="text-sm text-white/50 leading-relaxed mb-8">
            Every listing is verified by our system to ensure quality for buyers.
          </p>
        </div>
        <button @click="isAddModalOpen = true"
          :disabled="!isVerified"
          class="relative z-10 w-full bg-[#2d7a18] disabled:bg-white/5 disabled:text-white/20 text-white py-4 rounded-xl font-bold flex items-center justify-center gap-2 hover:bg-[#3a9e20] transition-all"
        >
          <PlusCircle :size="20" />
          List New Produce
        </button>

        <AddProductModal 
          :is-open="isAddModalOpen" 
          @close="isAddModalOpen = false" 
          @refresh="refreshData"
        />
      </div>
    </div>
  </div>
</template>
