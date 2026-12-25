// Windows Media Foundation H.264 + AAC MP4 muxer: the counterpart of `native/avf_muxer.m`.
#define COBJMACROS
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <mfapi.h>
#include <mfidl.h>
#include <mfreadwrite.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define HNS_PER_SEC 10000000ULL
#define TRY(expr) do { hr = (expr); if (FAILED(hr)) goto done; } while (0)

static HRESULT set_ratio(IMFMediaType *t, const GUID *key, uint32_t hi, uint32_t lo) {
    return IMFMediaType_SetUINT64(t, key, ((UINT64)hi << 32) | lo);
}

static HRESULT add_video(IMFSinkWriter *w, uint32_t width, uint32_t height, uint32_t fps, DWORD *stream) {
    IMFMediaType *out = NULL, *in = NULL;
    HRESULT hr;
    uint64_t bps = (uint64_t)width * height * fps * 3ULL / 20ULL; // 0.15 bits per pixel
    if (bps < 1000000ULL) bps = 1000000ULL;
    if (bps > 50000000ULL) bps = 50000000ULL;

    TRY(MFCreateMediaType(&out));
    TRY(IMFMediaType_SetGUID(out, &MF_MT_MAJOR_TYPE, &MFMediaType_Video));
    TRY(IMFMediaType_SetGUID(out, &MF_MT_SUBTYPE, &MFVideoFormat_H264));
    TRY(IMFMediaType_SetUINT32(out, &MF_MT_AVG_BITRATE, (UINT32)bps));
    TRY(IMFMediaType_SetUINT32(out, &MF_MT_INTERLACE_MODE, MFVideoInterlace_Progressive));
    TRY(set_ratio(out, &MF_MT_FRAME_SIZE, width, height));
    TRY(set_ratio(out, &MF_MT_FRAME_RATE, fps, 1));
    TRY(set_ratio(out, &MF_MT_PIXEL_ASPECT_RATIO, 1, 1));
    TRY(IMFSinkWriter_AddStream(w, out, stream));

    TRY(MFCreateMediaType(&in));
    TRY(IMFMediaType_SetGUID(in, &MF_MT_MAJOR_TYPE, &MFMediaType_Video));
    TRY(IMFMediaType_SetGUID(in, &MF_MT_SUBTYPE, &MFVideoFormat_RGB32));
    TRY(IMFMediaType_SetUINT32(in, &MF_MT_INTERLACE_MODE, MFVideoInterlace_Progressive));
    TRY(IMFMediaType_SetUINT32(in, &MF_MT_DEFAULT_STRIDE, width * 4u)); // positive: rows run top-down
    TRY(set_ratio(in, &MF_MT_FRAME_SIZE, width, height));
    TRY(set_ratio(in, &MF_MT_FRAME_RATE, fps, 1));
    TRY(set_ratio(in, &MF_MT_PIXEL_ASPECT_RATIO, 1, 1));
    TRY(IMFSinkWriter_SetInputMediaType(w, *stream, in, NULL));
done:
    if (in) IMFMediaType_Release(in);
    if (out) IMFMediaType_Release(out);
    return hr;
}

// `subtype` AAC takes `bytes_per_sec` as its 128 kbit/s target; PCM takes the raw rate.
static HRESULT make_audio_type(const GUID *subtype, uint32_t rate, uint32_t bytes_per_sec, uint32_t align, IMFMediaType **out) {
    HRESULT hr;
    TRY(MFCreateMediaType(out));
    TRY(IMFMediaType_SetGUID(*out, &MF_MT_MAJOR_TYPE, &MFMediaType_Audio));
    TRY(IMFMediaType_SetGUID(*out, &MF_MT_SUBTYPE, subtype));
    TRY(IMFMediaType_SetUINT32(*out, &MF_MT_AUDIO_BITS_PER_SAMPLE, 16));
    TRY(IMFMediaType_SetUINT32(*out, &MF_MT_AUDIO_SAMPLES_PER_SECOND, rate));
    TRY(IMFMediaType_SetUINT32(*out, &MF_MT_AUDIO_NUM_CHANNELS, 2));
    TRY(IMFMediaType_SetUINT32(*out, &MF_MT_AUDIO_AVG_BYTES_PER_SECOND, bytes_per_sec));
    if (align) TRY(IMFMediaType_SetUINT32(*out, &MF_MT_AUDIO_BLOCK_ALIGNMENT, align));
done:
    return hr;
}

static HRESULT add_audio(IMFSinkWriter *w, uint32_t rate, DWORD *stream) {
    IMFMediaType *out = NULL, *in = NULL;
    HRESULT hr;
    TRY(make_audio_type(&MFAudioFormat_AAC, rate, 16000u, 0u, &out));
    TRY(IMFSinkWriter_AddStream(w, out, stream));
    TRY(make_audio_type(&MFAudioFormat_PCM, rate, rate * 4u, 4u, &in));
    TRY(IMFSinkWriter_SetInputMediaType(w, *stream, in, NULL));
done:
    if (in) IMFMediaType_Release(in);
    if (out) IMFMediaType_Release(out);
    return hr;
}

static HRESULT write_sample(IMFSinkWriter *w, DWORD stream, IMFMediaBuffer *buf, DWORD len, uint64_t start, uint64_t end) {
    IMFSample *s = NULL;
    HRESULT hr;
    TRY(IMFMediaBuffer_SetCurrentLength(buf, len));
    TRY(MFCreateSample(&s));
    TRY(IMFSample_AddBuffer(s, buf));
    TRY(IMFSample_SetSampleTime(s, (LONGLONG)start));
    TRY(IMFSample_SetSampleDuration(s, (LONGLONG)(end - start)));
    TRY(IMFSinkWriter_WriteSample(w, stream, s));
done:
    if (s) IMFSample_Release(s);
    return hr;
}

// H.264 4:2:0 needs even dimensions, so an odd source repeats its last column or row.
static HRESULT write_frame(
    IMFSinkWriter *w, DWORD stream, const uint8_t *rgba, uint32_t sw, uint32_t sh,
    uint32_t dw, uint32_t dh, uint64_t start, uint64_t end
) {
    IMFMediaBuffer *buf = NULL;
    BYTE *dst = NULL;
    DWORD len = dw * dh * 4u;
    HRESULT hr;
    TRY(MFCreateMemoryBuffer(len, &buf));
    TRY(IMFMediaBuffer_Lock(buf, &dst, NULL, NULL));
    for (uint32_t y = 0; y < dh; y++) {
        const uint8_t *row = rgba + (size_t)(y < sh ? y : sh - 1u) * sw * 4u;
        for (uint32_t x = 0; x < dw; x++) {
            const uint8_t *p = row + (size_t)(x < sw ? x : sw - 1u) * 4u;
            *dst++ = p[2];
            *dst++ = p[1];
            *dst++ = p[0];
            *dst++ = 255u;
        }
    }
    TRY(IMFMediaBuffer_Unlock(buf));
    TRY(write_sample(w, stream, buf, len, start, end));
done:
    if (buf) IMFMediaBuffer_Release(buf);
    return hr;
}

static HRESULT write_pcm(IMFSinkWriter *w, DWORD stream, const uint8_t *pcm, uint64_t at, uint64_t n, uint32_t rate) {
    IMFMediaBuffer *buf = NULL;
    BYTE *dst = NULL;
    DWORD len = (DWORD)(n * 4u);
    HRESULT hr;
    TRY(MFCreateMemoryBuffer(len, &buf));
    TRY(IMFMediaBuffer_Lock(buf, &dst, NULL, NULL));
    memcpy(dst, pcm + at * 4u, len);
    TRY(IMFMediaBuffer_Unlock(buf));
    TRY(write_sample(w, stream, buf, len, at * HNS_PER_SEC / rate, (at + n) * HNS_PER_SEC / rate));
done:
    if (buf) IMFMediaBuffer_Release(buf);
    return hr;
}

static wchar_t *full_path(const uint8_t *utf8, uint64_t len) {
    if (len > 32767u) return NULL;
    int n = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, (const char *)utf8, (int)len, NULL, 0);
    if (n <= 0) return NULL;
    wchar_t *rel = calloc((size_t)n + 1u, sizeof(wchar_t));
    if (!rel) return NULL;
    MultiByteToWideChar(CP_UTF8, 0, (const char *)utf8, (int)len, rel, n);
    DWORD cap = GetFullPathNameW(rel, 0, NULL, NULL);
    wchar_t *full = cap ? calloc(cap, sizeof(wchar_t)) : NULL;
    if (full && !GetFullPathNameW(rel, cap, full, NULL)) {
        free(full);
        full = NULL;
    }
    free(rel);
    return full;
}

uint32_t bb_mp4_write_frames_and_pcm(
    const uint8_t *path_ptr, uint64_t path_len,
    uint32_t width, uint32_t height, uint32_t fps,
    const uint8_t *frames_rgba_ptr, uint64_t frames_rgba_len, uint32_t frame_count,
    const uint8_t *pcm16_ptr, uint64_t pcm16_len, uint32_t sample_rate
) {
    if (!path_ptr || path_len == 0 || width == 0 || height == 0 || fps == 0 || frame_count == 0) return 0u;
    if (width > 8192u || height > 8192u) return 0u;
    uint64_t frame_bytes = (uint64_t)width * height * 4ULL;
    if (!frames_rgba_ptr || frames_rgba_len / frame_bytes < frame_count) return 0u;

    wchar_t *path = full_path(path_ptr, path_len);
    if (!path) return 0u;

    IMFAttributes *attrs = NULL;
    IMFSinkWriter *writer = NULL;
    DWORD vstream = 0, astream = 0;
    BOOL mf_up = FALSE, opened = FALSE;
    uint32_t dw = (width + 1u) & ~1u, dh = (height + 1u) & ~1u;
    uint64_t audio_total = (pcm16_ptr && sample_rate > 0) ? pcm16_len / 4u : 0u;
    HRESULT hr;

    // RPC_E_CHANGED_MODE means the caller (the Studio UI thread) already set up COM; that works too.
    HRESULT com = CoInitializeEx(NULL, COINIT_MULTITHREADED);
    TRY(MFStartup(MF_VERSION, MFSTARTUP_LITE));
    mf_up = TRUE;
    TRY(MFCreateAttributes(&attrs, 1));
    TRY(IMFAttributes_SetGUID(attrs, &MF_TRANSCODE_CONTAINERTYPE, &MFTranscodeContainerType_MPEG4));
    TRY(MFCreateSinkWriterFromURL(path, NULL, attrs, &writer));
    opened = TRUE;
    TRY(add_video(writer, dw, dh, fps, &vstream));
    if (audio_total) TRY(add_audio(writer, sample_rate, &astream));
    TRY(IMFSinkWriter_BeginWriting(writer));

    // The sink writer blocks a stream that runs far ahead of the other, so feed both in time order.
    uint64_t audio_at = 0;
    for (uint32_t f = 0; f < frame_count; f++) {
        uint64_t start = f * HNS_PER_SEC / fps, end = (f + 1ULL) * HNS_PER_SEC / fps;
        TRY(write_frame(writer, vstream, frames_rgba_ptr + f * frame_bytes, width, height, dw, dh, start, end));
        uint64_t audio_end = (f + 1ULL) * sample_rate / fps;
        if (f + 1u == frame_count || audio_end > audio_total) audio_end = audio_total;
        while (audio_at < audio_end) {
            uint64_t n = audio_end - audio_at;
            if (n > 4096u) n = 4096u;
            TRY(write_pcm(writer, astream, pcm16_ptr, audio_at, n, sample_rate));
            audio_at += n;
        }
    }
    TRY(IMFSinkWriter_Finalize(writer));
done:
    if (writer) IMFSinkWriter_Release(writer);
    if (attrs) IMFAttributes_Release(attrs);
    if (mf_up) MFShutdown();
    if (SUCCEEDED(com)) CoUninitialize();
    if (FAILED(hr) && opened) DeleteFileW(path);
    free(path);
    return SUCCEEDED(hr) ? 1u : 0u;
}
