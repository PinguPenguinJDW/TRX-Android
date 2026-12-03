#pragma once

#ifdef __ANDROID__
    #include <GLES3/gl32.h>
    #include <GLES2/gl2ext.h>

    #define GLAPIENTRY GL_APIENTRY
    #define GL_FILL GL_FILL_NV
    #define GL_LINE GL_LINE_NV
    #define GL_TIME_ELAPSED GL_TIME_ELAPSED_EXT
    #define glClearDepth glClearDepthf
    #define glTexImage2DMultisample glTexStorage2DMultisample
    #define glVertexAttribI1ui(index, x) glVertexAttribI4ui(index, x, 0, 0, 1)
    #define glMultiDrawElementsBaseVertex TRX_GL_ES_MultiDrawElementsBaseVertex
    #define glPolygonMode TRX_GL_ES_PolygonMode
    #define glGetQueryObjectui64v TRX_GL_ES_GetQueryObjectui64v
    #define glMapBuffer TRX_GL_ES_MapBuffer

void TRX_GL_ES_Init(void);
void TRX_GL_ES_SetFrameRate(int fps);
int TRX_GL_ES_ClampSamples(int samples);
bool TRX_GL_HasAnisotropy(void);
bool TRX_GL_ES_HasTimerQueries(void);
void TRX_GL_ES_GetQueryObjectui64v(GLuint query, GLenum pname, GLuint64 *value);
void TRX_GL_ES_MultiDrawElementsBaseVertex(
    GLenum mode, const GLsizei *counts, GLenum type, const void *const *offsets,
    GLsizei draws, const GLint *bases);
void TRX_GL_ES_PolygonMode(GLenum face, GLenum mode);
void TRX_GL_GetPolygonMode(GLint modes[2]);
void *TRX_GL_ES_MapBuffer(GLenum target, GLenum access);
#else
    #include <GL/glew.h>

static inline bool TRX_GL_HasAnisotropy(void)
{
    return GLEW_EXT_texture_filter_anisotropic
        || GLEW_ARB_texture_filter_anisotropic;
}

static inline void TRX_GL_GetPolygonMode(GLint modes[2])
{
    glGetIntegerv(GL_POLYGON_MODE, modes);
}
#endif
