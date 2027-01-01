/**************************************************************************/
/*  main.h                                                                */
/**************************************************************************/
/*                         This file is part of:                          */
/*                             GODOT ENGINE                               */
/*                        https://godotengine.org                         */
/**************************************************************************/
/* Copyright (c) 2014-present Godot Engine contributors (see AUTHORS.md). */
/* Copyright (c) 2007-2014 Juan Linietsky, Ariel Manzur.                  */
/*                                                                        */
/* Permission is hereby granted, free of charge, to any person obtaining  */
/* a copy of this software and associated documentation files (the        */
/* "Software"), to deal in the Software without restriction, including    */
/* without limitation the rights to use, copy, modify, merge, publish,    */
/* distribute, sublicense, and/or sell copies of the Software, and to     */
/* permit persons to whom the Software is furnished to do so, subject to  */
/* the following conditions:                                              */
/*                                                                        */
/* The above copyright notice and this permission notice shall be         */
/* included in all copies or substantial portions of the Software.        */
/*                                                                        */
/* THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,        */
/* EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF     */
/* MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. */
/* IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY   */
/* CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT,   */
/* TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE      */
/* SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.                 */
/**************************************************************************/

#ifndef MAIN_H
#define MAIN_H

#include "core/error_list.h"
#include "core/os/thread.h"
#include "core/os/memory.h"
#include "core/typedefs.h"

template <class T>
class Vector;

class LogicEngine;
class MainLoop;

// A scoped borrow of both the selected engine and its platform-owned loop.
// Moves and use must remain on the acquiring thread. Check validity before use.
class LogicEngineLease {
	friend class Main;
	LogicEngine *engine = nullptr;
	MainLoop *loop = nullptr;
	Thread::ID thread = 0;

	LogicEngineLease(LogicEngine *p_engine, MainLoop *p_loop, Thread::ID p_thread);

public:
	LogicEngineLease() = default;
	~LogicEngineLease();
	LogicEngineLease(const LogicEngineLease &) = delete;
	LogicEngineLease &operator=(const LogicEngineLease &) = delete;
	LogicEngineLease(LogicEngineLease &&p_other);
	LogicEngineLease &operator=(LogicEngineLease &&p_other);
	explicit operator bool() const { return engine != nullptr; }
	LogicEngine *operator->() const;
	MainLoop *get_main_loop() const;
};

class Main {
	friend class LogicEngineLease;
	static void _release_logic_engine_lease(Thread::ID p_thread);
	static bool _publish_logic_engine_loop(MainLoop *p_loop);
	static bool _set_logic_engine(LogicEngine *p_engine, void *p_owner, void (*p_destroy)(void *));
	static void print_help(const char *p_binary);
	static uint64_t last_ticks;
	static uint32_t hide_print_fps_attempts;
	static uint32_t frames;
	static uint32_t frame;
	static bool force_redraw_requested;
	static int iterating;
	static bool agile_input_event_flushing;

public:
	// Construct the exact type and retain its original allocation address for destruction.
	// Select once after setup2 and before start. Rejected instances are destroyed here.
	// The MainLoop remains platform-owned.
	template <class T, class... Args>
	static bool create_logic_engine(Args &&...p_args) {
		static_assert(std::is_convertible<T *, LogicEngine *>::value, "T must implement LogicEngine");
		T *owner = memnew(T(static_cast<Args &&>(p_args)...));
		if (!_set_logic_engine(static_cast<LogicEngine *>(owner), owner, [](void *p_ptr) { memdelete(static_cast<T *>(p_ptr)); })) {
			memdelete(owner);
			return false;
		}
		return true;
	}
	// Empty before the loop exists and after shutdown begins. Keep the lease
	// alive for the entire call, including use of its borrowed MainLoop.
	static LogicEngineLease acquire_logic_engine();
	// Platform finish may run inside delete_main_loop after admission is closed.
	// Only the cleanup thread may use that phase.
	static bool finish_logic_engine(MainLoop *p_loop);

	static bool is_project_manager();
#ifdef TOOLS_ENABLED
	enum CLIScope {
		CLI_SCOPE_TOOL, // Editor and project manager.
		CLI_SCOPE_PROJECT,
	};
	static const Vector<String> &get_forwardable_cli_arguments(CLIScope p_scope);
#endif

	static Error setup(const char *execpath, int argc, char *argv[], bool p_second_phase = true);
	static Error setup2(Thread::ID p_main_tid_override = 0);
	static bool start();

	static bool iteration();
	static void force_redraw();

	static bool is_iterating();

	static void cleanup(bool p_force = false);
};

#endif // MAIN_H
