#ifdef __ANDROID__
    #include <trx/gl/api.h>

    #include <SDL2/SDL_video.h>

static PFNGLMULTIDRAWELEMENTSBASEVERTEXEXTPROC m_MultiDraw;
static PFNGLPOLYGONMODENVPROC m_PolygonMode;
static PFNGLGETQUERYOBJECTUI64VEXTPROC m_GetQueryResult;
static bool m_HasAnisotropy;

void TRX_GL_ES_Init(void)
{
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
