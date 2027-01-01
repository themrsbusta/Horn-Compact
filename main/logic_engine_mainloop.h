// Copyright (c) 2026 Panthera Research
// SPDX-License-Identifier: MIT

#ifndef LOGIC_ENGINE_MAINLOOP_H
#define LOGIC_ENGINE_MAINLOOP_H

#include "core/os/main_loop.h"
#include "main/logic_engine.h"

// The host owns the loop and routes each call through this adapter once.
class MainLoopLogicEngine final : public LogicEngine {
public:
	void init(MainLoop &p_loop) override {
		p_loop.init();
	}

	void iteration_prepare(MainLoop &p_loop) override {
		p_loop.iteration_prepare();
	}

	bool iteration(MainLoop &p_loop, float p_delta) override {
		return p_loop.iteration(p_delta);
	}

	void iteration_end(MainLoop &p_loop) override {
		p_loop.iteration_end();
	}

	bool idle(MainLoop &p_loop, float p_delta) override {
		return p_loop.idle(p_delta);
	}

	void input_event(MainLoop &p_loop, const Ref<InputEvent> &p_event) override {
		p_loop.input_event(p_event);
	}

	void input_text(MainLoop &p_loop, const String &p_text) override {
		p_loop.input_text(p_text);
	}

	void notification(MainLoop &p_loop, int p_notification, bool p_reversed = false) override {
		p_loop.notification(p_notification, p_reversed);
	}

	void drop_files(MainLoop &p_loop, const Vector<String> &p_files, int p_from_screen) override {
		p_loop.drop_files(p_files, p_from_screen);
	}

	void global_menu_action(MainLoop &p_loop, const Variant &p_id, const Variant &p_meta) override {
		p_loop.global_menu_action(p_id, p_meta);
	}

	void finish(MainLoop &p_loop) override {
		p_loop.finish();
	}
};

#endif // LOGIC_ENGINE_MAINLOOP_H
