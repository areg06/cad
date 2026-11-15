cmake_minimum_required(VERSION 3.18)
project(AeroWorkbenchTerminal LANGUAGES C CXX)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)
set(CMAKE_AUTOMOC ON)
set(CMAKE_AUTOUIC ON)
find_package(Qt6 6.11.3 EXACT REQUIRED COMPONENTS Core Gui Widgets)
foreach(MODULE Core Gui Widgets)
  set_target_properties(Qt6::${MODULE} PROPERTIES IMPORTED_LOCATION_RELEASE
    "${AWB_HOST_RESOURCES}/lib/libQt6${MODULE}.6.11.3.dylib")
endforeach()
include(GenerateExportHeader)
if(NOT EXISTS "${AWB_QTERM_SOURCE}/lib/qtermwidget.cpp")
  message(FATAL_ERROR "Pass the verified QTermWidget2.5.0 source directory")
endif()
set(QTERMWIDGET_VERSION "2.5.0")
set(QTERMWIDGET_VERSION_MAJOR "2")
set(QTERMWIDGET_VERSION_MINOR "5")
set(QTERMWIDGET_VERSION_PATCH "0")
configure_file("${AWB_QTERM_SOURCE}/lib/qtermwidget_version.h.in"
               "${CMAKE_CURRENT_BINARY_DIR}/lib/qtermwidget_version.h" @ONLY)
set(QTERM_SOURCES
  BlockArray ColorScheme Emulation Filter History HistorySearch Hyperlink
  KeyboardTranslator konsole_wcwidth kprocess kpty kptydevice kptyprocess Pty
  qtermwidget Screen ScreenWindow SearchBar Session ShellCommand
  TerminalCharacterDecoder TerminalDisplay tools Vt102Emulation)
set(SOURCES shim.cpp)
foreach(NAME IN LISTS QTERM_SOURCES)
  list(APPEND SOURCES "${AWB_QTERM_SOURCE}/lib/${NAME}.cpp")
endforeach()
add_library(awb_terminal SHARED ${SOURCES})
set_target_properties(awb_terminal PROPERTIES
  AUTOMOC_EXECUTABLE "${AWB_HOST_RESOURCES}/lib/qt6/moc"
  AUTOUIC_EXECUTABLE "${AWB_HOST_RESOURCES}/lib/qt6/uic")
generate_export_header(awb_terminal
  EXPORT_FILE_NAME "${CMAKE_CURRENT_BINARY_DIR}/lib/qtermwidget_export.h"
  BASE_NAME QTERMWIDGET)
target_include_directories(awb_terminal PRIVATE
  "${AWB_QTERM_SOURCE}/lib" "${CMAKE_CURRENT_BINARY_DIR}/lib"
  "${CMAKE_CURRENT_BINARY_DIR}")
set_property(TARGET awb_terminal PROPERTY AUTOUIC_SEARCH_PATHS "${AWB_QTERM_SOURCE}/lib")
target_link_libraries(awb_terminal PRIVATE Qt6::Widgets)
target_compile_definitions(awb_terminal PRIVATE
  HAVE_POSIX_OPENPT HAVE_SYS_TIME_H HAVE_UTMPX UTMPX_COMPAT
  "KB_LAYOUT_DIR=\"${AWB_QTERM_SOURCE}/lib/kb-layouts\""
  "COLORSCHEMES_DIR=\"${AWB_QTERM_SOURCE}/lib/color-schemes\""
  "TRANSLATIONS_DIR=\"${CMAKE_CURRENT_BINARY_DIR}/translations\"")
set_target_properties(awb_terminal PROPERTIES
  BUILD_RPATH "${AWB_HOST_RESOURCES}/lib"
  INSTALL_RPATH "${AWB_HOST_RESOURCES}/lib")
