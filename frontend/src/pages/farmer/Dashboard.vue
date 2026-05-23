<script setup>
import { ref, computed } from 'vue';
import { useAuthStore } from '../../stores/auth';
import { useRouter } from 'vue-router';
import {
  LayoutDashboard, Package,
  Wallet, History, Settings, LogOut, ShoppingBag,
  CheckCircle2, User, KeyRound
} from 'lucide-vue-next';

const auth = useAuthStore();
const router = useRouter();

const userName = computed(() => auth.user?.fullName || 'Farmer');
const isVerified = computed(() => auth.user?.isVerified || false);
const showSettingsMenu = ref(false);

const toggleSettings = () => {
  showSettingsMenu.value = !showSettingsMenu.value;
};

const handleSettingsAction = (action) => {
  showSettingsMenu.value = false;
  if (action === 'profile') {
    router.push('/complete-profile');
  } else if (action === 'password') {
    alert('Password change feature coming soon.');
  }
};
</script>

<template>
  <div class="min-h-screen bg-[#061209] flex text-[#f0ede4] font-sans">
    
    <aside class="w-64 border-r border-white/5 bg-[#0d2010] flex flex-col">
      <div class="p-6 flex items-center gap-3">
        <div class="w-8 h-8 bg-[#2d7a18] rounded-full flex items-center justify-center">
          <Wallet class="text-white" :size="16" />
        </div>
        <span class="font-serif text-xl font-semibold">FarmPay<span class="text-[#5cb83a]">.</span></span>
      </div>

      <nav class="flex-1 px-4 space-y-2 mt-4">
        <router-link to="/farmer" class="flex items-center gap-3 px-4 py-3 rounded-xl text-white/40 hover:bg-white/5 hover:text-white transition-all" active-class="bg-[#5cb83a]/10 text-[#5cb83a] font-bold">
          <LayoutDashboard :size="20" /> Dashboard
        </router-link>
        <router-link to="/marketplace" class="flex items-center gap-3 px-4 py-3 rounded-xl text-white/40 hover:bg-white/5 hover:text-white transition-all">
          <ShoppingBag :size="20" /> Market View
        </router-link>
        <router-link v-for="link in [
          { to: '/farmer/inventory', icon: Package, label: 'My Harvest' },
          { to: '/farmer/payouts', icon: Wallet, label: 'Payouts' },
          { to: '/farmer/history', icon: History, label: 'Order History' }
        ]" :key="link.to" :to="link.to" class="flex items-center gap-3 px-4 py-3 rounded-xl text-white/40 hover:bg-white/5 hover:text-white transition-all" active-class="bg-[#5cb83a]/10 text-[#5cb83a] font-bold">
          <component :is="link.icon" :size="20" /> {{ link.label }}
        </router-link>
      </nav>

      <div class="p-4 border-t border-white/5">
        <button @click="auth.logout" class="flex items-center gap-3 px-4 py-3 w-full text-red-400/60 hover:text-red-400 hover:bg-red-400/5 rounded-xl transition-all">
          <LogOut :size="20" /> Logout
        </button>
      </div>
    </aside>

    <main class="flex-1 flex flex-col">
      <header class="h-20 border-b border-white/5 flex items-center justify-between px-8 bg-[#061209]/50 backdrop-blur-md sticky top-0 z-10">
        <div>
          <h2 class="text-sm font-bold text-white/40 uppercase tracking-widest">Welcome back,</h2>
          <p class="text-xl font-serif">{{ userName }}</p>
        </div>
        <div class="flex items-center gap-4">
          <button @click="router.push('/marketplace')" class="hidden lg:flex items-center gap-2 px-4 py-2 bg-white/5 border border-white/10 rounded-xl text-xs font-bold uppercase tracking-widest hover:bg-white/10 transition-all cursor-pointer">
             <ShoppingBag :size="14" /> Market View
          </button>
          <div v-if="isVerified" class="flex items-center gap-2 px-3 py-1 bg-[#5cb83a]/10 border border-[#5cb83a]/20 rounded-full text-[#5cb83a] text-[10px] font-bold uppercase">
            <CheckCircle2 :size="12" /> Verified Farmer
          </div>
          <div class="relative">
            <button @click="toggleSettings" class="w-10 h-10 rounded-full bg-white/5 border border-white/10 flex items-center justify-center hover:bg-white/10 transition-all cursor-pointer">
              <Settings :size="18" class="text-white/60" />
            </button>
            <div v-if="showSettingsMenu" class="absolute right-0 top-12 w-48 bg-[#0d2010] border border-white/10 rounded-xl shadow-2xl overflow-hidden z-50">
              <button @click="handleSettingsAction('profile')" class="w-full flex items-center gap-3 px-4 py-3 text-xs text-white/70 hover:bg-white/5 transition-all">
                <User :size="14" /> View Profile
              </button>
              <button @click="handleSettingsAction('password')" class="w-full flex items-center gap-3 px-4 py-3 text-xs text-white/70 hover:bg-white/5 transition-all">
                <KeyRound :size="14" /> Change Password
              </button>
            </div>
          </div>
        </div>
      </header>

      <router-view />
    </main>
  </div>
</template>
