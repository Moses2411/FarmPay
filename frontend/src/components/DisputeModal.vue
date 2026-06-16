<script setup>
import { ref, nextTick, onBeforeUnmount } from 'vue';
import { createDispute } from '@/api/api';
import { X, Camera, Loader2, ScanEye, AlertTriangle, CheckCircle, RotateCcw, AlertCircle } from 'lucide-vue-next';

const props = defineProps({
  isOpen: Boolean,
  order: Object
});
const emit = defineEmits(['close', 'refresh']);

const isSubmitting = ref(false);
const isScanning = ref(false);
const imageFile = ref(null);
const imagePreview = ref(null);
const scanResult = ref(null);
const scanComplete = ref(false);
const submitError = ref('');

const videoRef = ref(null);
const canvasRef = ref(null);
const cameraActive = ref(false);
const cameraError = ref('');
let videoStream = null;

const reason = ref('');

const startCamera = async () => {
  cameraError.value = '';
  cameraActive.value = true;
  try {
    videoStream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: 'environment', width: { ideal: 1280 }, height: { ideal: 720 } },
      audio: false,
    });
    await nextTick();
    if (videoRef.value) {
      videoRef.value.srcObject = videoStream;
    }
  } catch (err) {
    cameraError.value = 'Camera access denied. Please allow camera permissions and try again.';
    cameraActive.value = false;
  }
};

const stopCamera = () => {
  if (videoStream) {
    videoStream.getTracks().forEach(track => track.stop());
    videoStream = null;
  }
  cameraActive.value = false;
};

const capturePhoto = () => {
  if (!videoRef.value || !canvasRef.value) return;
  const video = videoRef.value;
  const canvas = canvasRef.value;
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  const ctx = canvas.getContext('2d');
  ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
  canvas.toBlob((blob) => {
    if (blob) {
      const file = new File([blob], `dispute_${Date.now()}.jpg`, { type: 'image/jpeg' });
      imageFile.value = file;
      imagePreview.value = URL.createObjectURL(file);
      scanResult.value = null;
      scanComplete.value = false;
      stopCamera();
    }
  }, 'image/jpeg', 0.92);
};

const retakePhoto = () => {
  imageFile.value = null;
  imagePreview.value = null;
  scanResult.value = null;
  scanComplete.value = false;
  submitError.value = '';
  startCamera();
};

const handleSubmit = async () => {
  if (!imageFile.value || !reason.value.trim()) return;

  try {
    isSubmitting.value = true;
    isScanning.value = true;
    submitError.value = '';

    const formData = new FormData();
    formData.append('order_id', props.order.id);
    formData.append('reason', reason.value.trim());
    formData.append('image', imageFile.value);

    const response = await createDispute(formData);

    scanResult.value = {
      is_healthy: !response.disease_detected,
      disease_name: response.disease_name || null,
    };
    scanComplete.value = true;

    setTimeout(() => {
      emit('refresh');
      emit('close');
      resetForm();
    }, 2000);

  } catch (err) {
    submitError.value = err.detail || 'Failed to submit dispute. Please try again.';
    isSubmitting.value = false;
    isScanning.value = false;
  }
};

const resetForm = () => {
  reason.value = '';
  imageFile.value = null;
  imagePreview.value = null;
  scanResult.value = null;
  scanComplete.value = false;
  submitError.value = '';
  stopCamera();
};

const close = () => {
  resetForm();
  emit('close');
};

onBeforeUnmount(() => {
  stopCamera();
});
</script>

<template>
  <div v-if="isOpen" class="fixed inset-0 z-60 flex items-center justify-center p-4 bg-[#061209]/95 backdrop-blur-md">
    <div class="bg-[#0d2010] border border-white/10 w-full max-w-xl rounded-[2.5rem] p-8 md:p-10 relative shadow-2xl overflow-y-auto max-h-[95vh]">

      <button @click="close" class="absolute top-8 right-8 text-white/20 hover:text-white transition-colors">
        <X :size="20" />
      </button>

      <div class="mb-8 text-center md:text-left">
        <h2 class="text-2xl font-serif text-[#f0ede4]">Report an Issue</h2>
        <p class="text-white/40 text-sm mt-1">Take a live photo of the product for AI verification.</p>
        <p class="text-[10px] text-white/20 mt-1">Order #{{ props.order?.id?.slice(-8) }}</p>
      </div>

      <form @submit.prevent="handleSubmit" class="space-y-6">
        <div class="space-y-2">
          <label class="text-[10px] uppercase tracking-widest text-white/30 font-bold ml-1">Evidence Photo</label>

          <div v-if="cameraActive" class="relative h-64 w-full bg-black rounded-3xl overflow-hidden">
            <video ref="videoRef" autoplay playsinline class="w-full h-full object-cover" />
            <canvas ref="canvasRef" class="hidden" />
            <div class="absolute bottom-4 left-0 right-0 flex justify-center gap-4">
              <button type="button" @click="capturePhoto" class="w-16 h-16 rounded-full bg-[#5cb83a] border-4 border-white/30 flex items-center justify-center hover:bg-[#4da330] transition-all active:scale-90">
                <div class="w-12 h-12 rounded-full bg-white/90" />
              </button>
              <button type="button" @click="stopCamera" class="w-12 h-12 rounded-full bg-white/10 border border-white/20 flex items-center justify-center hover:bg-white/20 transition-all">
                <X :size="20" class="text-white" />
              </button>
            </div>
          </div>

          <div v-else-if="imagePreview" class="group relative h-64 w-full rounded-3xl overflow-hidden">
            <img :src="imagePreview" class="w-full h-full object-cover" />
            <div class="absolute inset-0 bg-black/40 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center gap-3">
              <button type="button" @click="retakePhoto" class="px-4 py-2 rounded-xl bg-white/20 text-white text-xs font-bold uppercase flex items-center gap-2 hover:bg-white/30 transition-all">
                <RotateCcw :size="14" /> Retake
              </button>
            </div>
            <div v-if="isScanning" class="absolute inset-0 bg-[#061209]/80 backdrop-blur-sm flex flex-col items-center justify-center">
              <ScanEye class="text-[#5cb83a] animate-bounce mb-2" :size="32" />
              <div class="w-32 h-1 bg-white/10 rounded-full overflow-hidden">
                <div class="h-full bg-[#5cb83a] animate-[loading_2.5s_ease-in-out]"></div>
              </div>
              <span class="text-[10px] text-[#5cb83a] mt-2 uppercase font-bold tracking-widest">AI Analyzing...</span>
            </div>
          </div>

          <div v-else class="relative h-48 w-full border-2 border-dashed border-white/10 rounded-3xl flex flex-col items-center justify-center bg-white/5 cursor-pointer hover:border-[#5cb83a]/50 transition-all" @click="startCamera">
            <Camera class="text-white/20 mb-2" :size="32" />
            <span class="text-xs text-white/40 font-medium">Tap to open camera</span>
            <span class="text-[10px] text-white/20 mt-1">Gallery uploads not allowed</span>
          </div>

          <p v-if="cameraError" class="text-red-400 text-xs text-center">{{ cameraError }}</p>

          <div v-if="scanComplete" class="p-4 rounded-2xl border" :class="scanResult?.is_healthy ? 'bg-amber-500/10 border-amber-500/20' : 'bg-red-500/10 border-red-500/20'">
            <div class="flex items-start gap-3">
              <CheckCircle v-if="scanResult?.is_healthy" class="text-amber-400 shrink-0 mt-0.5" :size="20" />
              <AlertTriangle v-else class="text-red-400 shrink-0 mt-0.5" :size="20" />
              <div>
                <p class="font-bold" :class="scanResult?.is_healthy ? 'text-amber-400' : 'text-red-400'">
                  {{ scanResult?.is_healthy ? 'No disease detected' : 'Issue Detected' }}
                </p>
                <p v-if="!scanResult?.is_healthy && scanResult?.disease_name" class="text-sm text-red-300 mt-1">
                  {{ scanResult.disease_name }}
                </p>
                <p class="text-[10px] text-white/40 mt-1">
                  Dispute submitted. The seller and admin will review your report.
                </p>
              </div>
            </div>
          </div>
        </div>

        <div>
          <textarea v-model="reason" placeholder="Describe the issue with your order..." required
                    class="w-full bg-white/5 border border-white/10 rounded-2xl py-4 px-6 outline-none focus:border-[#5cb83a] text-sm resize-none h-24"
                    :disabled="isSubmitting" />
        </div>

        <p v-if="submitError" class="text-red-400 text-xs text-center flex items-center justify-center gap-1">
          <AlertCircle :size="12" /> {{ submitError }}
        </p>

        <button
          type="submit"
          :disabled="isSubmitting || !imageFile || !reason.trim()"
          class="w-full bg-red-500 hover:bg-red-600 text-white py-5 rounded-2xl font-bold flex items-center justify-center gap-2 transition-all disabled:opacity-30"
        >
          <template v-if="!isSubmitting">
            <AlertTriangle :size="20" /> Submit Dispute
          </template>
          <template v-else>
            <Loader2 class="animate-spin" :size="20" />
            {{ isScanning ? 'AI Analyzing...' : 'Submitting...' }}
          </template>
        </button>
      </form>
    </div>
  </div>
</template>

<style scoped>
@keyframes loading {
  0% { width: 0%; }
  100% { width: 100%; }
}
</style>