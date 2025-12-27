#----------------------------------------------------------------
# Generated CMake target import file for configuration "Release".
#----------------------------------------------------------------

# Commands may need to know the format version.
set(CMAKE_IMPORT_FILE_VERSION 1)

# Import target "IE::inference_engine_transformations" for configuration "Release"
set_property(TARGET IE::inference_engine_transformations APPEND PROPERTY IMPORTED_CONFIGURATIONS RELEASE)
set_target_properties(IE::inference_engine_transformations PROPERTIES
  IMPORTED_LOCATION_RELEASE "${_IMPORT_PREFIX}/deployment_tools/inference_engine/lib/armv7l/libinference_engine_transformations.so"
  IMPORTED_SONAME_RELEASE "libinference_engine_transformations.so"
  )

list(APPEND _IMPORT_CHECK_TARGETS IE::inference_engine_transformations )
list(APPEND _IMPORT_CHECK_FILES_FOR_IE::inference_engine_transformations "${_IMPORT_PREFIX}/deployment_tools/inference_engine/lib/armv7l/libinference_engine_transformations.so" )

# Import target "IE::inference_engine" for configuration "Release"
set_property(TARGET IE::inference_engine APPEND PROPERTY IMPORTED_CONFIGURATIONS RELEASE)
set_target_properties(IE::inference_engine PROPERTIES
  IMPORTED_LOCATION_RELEASE "${_IMPORT_PREFIX}/deployment_tools/inference_engine/lib/armv7l/libinference_engine.so"
  IMPORTED_SONAME_RELEASE "libinference_engine.so"
  )

list(APPEND _IMPORT_CHECK_TARGETS IE::inference_engine )
list(APPEND _IMPORT_CHECK_FILES_FOR_IE::inference_engine "${_IMPORT_PREFIX}/deployment_tools/inference_engine/lib/armv7l/libinference_engine.so" )

# Import target "IE::inference_engine_c_api" for configuration "Release"
set_property(TARGET IE::inference_engine_c_api APPEND PROPERTY IMPORTED_CONFIGURATIONS RELEASE)
set_target_properties(IE::inference_engine_c_api PROPERTIES
  IMPORTED_LOCATION_RELEASE "${_IMPORT_PREFIX}/deployment_tools/inference_engine/lib/armv7l/libinference_engine_c_api.so"
  IMPORTED_SONAME_RELEASE "libinference_engine_c_api.so"
  )

list(APPEND _IMPORT_CHECK_TARGETS IE::inference_engine_c_api )
list(APPEND _IMPORT_CHECK_FILES_FOR_IE::inference_engine_c_api "${_IMPORT_PREFIX}/deployment_tools/inference_engine/lib/armv7l/libinference_engine_c_api.so" )

# Commands beyond this point should not need to know the version.
set(CMAKE_IMPORT_FILE_VERSION)
