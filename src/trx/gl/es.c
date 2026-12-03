#ifdef __ANDROID__
    #include <trx/gl/api.h>

    #include <trx/core/log.h>
    #include <SDL2/SDL_system.h>
    #include <SDL2/SDL_video.h>
    #include <jni.h>

static PFNGLMULTIDRAWELEMENTSBASEVERTEXEXTPROC m_MultiDraw;
static PFNGLPOLYGONMODENVPROC m_PolygonMode;
static PFNGLGETQUERYOBJECTUI64VEXTPROC m_GetQueryResult;
static bool m_HasAnisotropy;
static unsigned m_SampleMask;

static unsigned M_SupportedSamples(const GLenum target, const GLenum format)
{
    GLint count = 0;
    glGetInternalformativ(target, format, GL_NUM_SAMPLE_COUNTS, 1, &count);
    unsigned mask = 1u << 1;
    if (count > 0) {
        GLint samples[count];
        glGetInternalformativ(target, format, GL_SAMPLES, count, samples);
        for (int i = 0; i < count; i++) {
            if (samples[i] > 0 && samples[i] <= 8) {
                mask |= 1u << samples[i];
            }
        }
    }
    return mask;
}

int TRX_GL_ES_ClampSamples(const int samples)
{
    for (int n = 8; n > 1; n /= 2) {
        if (n <= samples && (m_SampleMask & (1u << n))) {
            return n;
        }
    }
    return 1;
}

void TRX_GL_ES_SetFrameRate(const int fps)
{
    JNIEnv *const env = SDL_AndroidGetJNIEnv();
    jobject activity = SDL_AndroidGetActivity();
    if (activity == nullptr) {
        return;
    }
    jclass cls = (*env)->GetObjectClass(env, activity);
    jmethodID method = (*env)->GetMethodID(env, cls, "setGameRefreshRate", "(I)V");
    if (method != nullptr) {
        (*env)->CallVoidMethod(env, activity, method, fps);
    }
    if ((*env)->ExceptionCheck(env)) {
        (*env)->ExceptionClear(env);
        LOG_WARNING("Android display frame-rate request failed");
    }
    (*env)->DeleteLocalRef(env, cls);
    (*env)->DeleteLocalRef(env, activity);
}


void TRX_GL_ES_Init(void)
{
    m_SampleMask = M_SupportedSamples(GL_TEXTURE_2D_MULTISAMPLE, GL_RGBA8)
        & M_SupportedSamples(GL_RENDERBUFFER, GL_DEPTH24_STENCIL8);
    LOG_INFO("Android MSAA sample mask %#x", m_SampleMask);
    m_HasAnisotropy =
        SDL_GL_ExtensionSupported("GL_EXT_texture_filter_anisotropic");
    m_MultiDraw = nullptr;
    if (SDL_GL_ExtensionSupported("GL_EXT_multi_draw_arrays")
        && (SDL_GL_ExtensionSupported("GL_OES_draw_elements_base_vertex")
            || SDL_GL_ExtensionSupported("GL_EXT_draw_elements_base_vertex"))) {
        m_MultiDraw =
            (PFNGLMULTIDRAWELEMENTSBASEVERTEXEXTPROC)SDL_GL_GetProcAddress(
                "glMultiDrawElementsBaseVertexEXT");
    }
    m_GetQueryResult = SDL_GL_ExtensionSupported("GL_EXT_disjoint_timer_query")
        ? (PFNGLGETQUERYOBJECTUI64VEXTPROC)SDL_GL_GetProcAddress(
              "glGetQueryObjectui64vEXT")
        : nullptr;
    m_PolygonMode = SDL_GL_ExtensionSupported("GL_NV_polygon_mode")
        ? (PFNGLPOLYGONMODENVPROC)SDL_GL_GetProcAddress("glPolygonModeNV")
        : nullptr;
}

bool TRX_GL_HasAnisotropy(void)
{
    return m_HasAnisotropy;
}

bool TRX_GL_ES_HasTimerQueries(void)
{
    return m_GetQueryResult != nullptr;
}

void TRX_GL_ES_GetQueryObjectui64v(GLuint query, GLenum pname, GLuint64 *value)
{
    m_GetQueryResult(query, pname, value);
}

void TRX_GL_ES_MultiDrawElementsBaseVertex(
    GLenum mode, const GLsizei *counts, GLenum type, const void *const *offsets,
    GLsizei draws, const GLint *bases)
{
    if (m_MultiDraw != nullptr) {
        m_MultiDraw(mode, counts, type, offsets, draws, bases);
    } else {
        for (GLsizei i = 0; i < draws; i++) {
            glDrawElementsBaseVertex(
                mode, counts[i], type, offsets[i], bases[i]);
        }
    }
}

void TRX_GL_ES_PolygonMode(GLenum face, GLenum mode)
{
    if (m_PolygonMode != nullptr) {
        m_PolygonMode(face, mode);
    }
}

void TRX_GL_GetPolygonMode(GLint modes[2])
{
    if (m_PolygonMode != nullptr) {
        glGetIntegerv(GL_POLYGON_MODE_NV, modes);
    } else {
        modes[0] = modes[1] = GL_FILL;
    }
}

void *TRX_GL_ES_MapBuffer(GLenum target, GLenum access)
{
    GLint size = 0;
    glGetBufferParameteriv(target, GL_BUFFER_SIZE, &size);
    return glMapBufferRange(
        target, 0, size,
        access == GL_READ_ONLY        ? GL_MAP_READ_BIT
            : access == GL_WRITE_ONLY ? GL_MAP_WRITE_BIT
                                      : GL_MAP_READ_BIT | GL_MAP_WRITE_BIT);
}
#endif
