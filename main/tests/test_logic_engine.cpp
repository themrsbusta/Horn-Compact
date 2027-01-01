// Copyright (c) 2026 Panthera Research
// SPDX-License-Identifier: MIT

#include "test_logic_engine.h"

#ifdef DEBUG_ENABLED

#include "core/os/main_loop.h"
#include "core/os/os.h"
#include "main/logic_engine.h"

namespace {

class RecordingLoop : public MainLoop {
protected:
	void _notificationv(int p_what, bool p_reversed) override {
		MainLoop::_notificationv(p_what, p_reversed);
		if (p_what == 9001) {
			notifications++;
			last_reversed = p_reversed;
		}
	}

public:
	int *destroyed;
	int inits = 0;
	int prepares = 0;
	int steps = 0;
	int ends = 0;
	int idles = 0;
	int events = 0;
	int texts = 0;
	int notifications = 0;
	int drops = 0;
	int menus = 0;
	int finishes = 0;
	float last_step = 0;
	float last_idle = 0;
	const InputEvent *last_event = nullptr;
	String last_text;
	Vector<String> last_files;
	int last_screen = -1;
	Variant last_id;
	Variant last_meta;
	bool last_reversed = false;

	explicit RecordingLoop(int *p_destroyed) :
			destroyed(p_destroyed) {}
	~RecordingLoop() override { (*destroyed)++; }

	void init() override { inits++; }
	void iteration_prepare() override { prepares++; }
	bool iteration(float p_time) override {
		steps++;
		last_step = p_time;
		return p_time > 0.1f;
	}
	void iteration_end() override { ends++; }
	bool idle(float p_time) override {
		idles++;
		last_idle = p_time;
		return p_time < 0.01f;
	}
	void input_event(const Ref<InputEvent> &p_event) override {
		events++;
		last_event = p_event.ptr();
	}
	void input_text(const String &p_text) override {
		texts++;
		last_text = p_text;
	}
	void drop_files(const Vector<String> &p_files, int p_from_screen) override {
		drops++;
		last_files = p_files;
		last_screen = p_from_screen;
	}
	void global_menu_action(const Variant &p_id, const Variant &p_meta) override {
		menus++;
		last_id = p_id;
		last_meta = p_meta;
	}
	void finish() override { finishes++; }
};

// Test-only forwarding implementation. The loop remains owned by the test.
class ForwardingTestLogicEngine : public LogicEngine {
	int *destroyed;

public:
	explicit ForwardingTestLogicEngine(int *p_destroyed) :
			destroyed(p_destroyed) {}
	~ForwardingTestLogicEngine() override { (*destroyed)++; }

	void init(MainLoop &p_loop) override { p_loop.init(); }
	void iteration_prepare(MainLoop &p_loop) override { p_loop.iteration_prepare(); }
	bool iteration(MainLoop &p_loop, float p_delta) override { return p_loop.iteration(p_delta); }
	void iteration_end(MainLoop &p_loop) override { p_loop.iteration_end(); }
	bool idle(MainLoop &p_loop, float p_delta) override { return p_loop.idle(p_delta); }
	void input_event(MainLoop &p_loop, const Ref<InputEvent> &p_event) override { p_loop.input_event(p_event); }
	void input_text(MainLoop &p_loop, const String &p_text) override { p_loop.input_text(p_text); }
	void notification(MainLoop &p_loop, int p_what, bool p_reversed) override { p_loop.notification(p_what, p_reversed); }
	void drop_files(MainLoop &p_loop, const Vector<String> &p_files, int p_from_screen) override { p_loop.drop_files(p_files, p_from_screen); }
	void global_menu_action(MainLoop &p_loop, const Variant &p_id, const Variant &p_meta) override { p_loop.global_menu_action(p_id, p_meta); }
	void finish(MainLoop &p_loop) override { p_loop.finish(); }
};

} // namespace

namespace TestLogicEngine {

MainLoop *test() {
	int failures = 0;
#define CHECK_LOGIC_ENGINE(m_condition) \
	if (!(m_condition)) { \
		OS::get_singleton()->print("Logic engine FAIL at line %d: %s\n", __LINE__, #m_condition); \
		failures++; \
	}

	int destroyed_loops = 0;
	int destroyed_engines = 0;
	RecordingLoop *loop = memnew(RecordingLoop(&destroyed_loops));
	LogicEngine *engine = memnew(ForwardingTestLogicEngine(&destroyed_engines));

	Ref<InputEvent> event;
	event.instance();
	String text = "test input";
	Vector<String> files;
	files.push_back("res://test.txt");
	Variant id = 17;
	Variant meta = "test metadata";

	engine->init(*loop);
	engine->iteration_prepare(*loop);
	bool exit_first_step = engine->iteration(*loop, 0.0625f);
	engine->iteration_end(*loop);
	bool exit_idle = engine->idle(*loop, 0.0625f);
	engine->input_event(*loop, event);
	engine->input_text(*loop, text);
	engine->notification(*loop, 9001, true);
	engine->drop_files(*loop, files, 2);
	engine->global_menu_action(*loop, id, meta);
	engine->iteration_prepare(*loop);
	bool exit_step = engine->iteration(*loop, 0.25f);
	engine->finish(*loop);

	CHECK_LOGIC_ENGINE(!exit_first_step && exit_step);
	CHECK_LOGIC_ENGINE(!exit_idle);
	CHECK_LOGIC_ENGINE(loop->inits == 1 && loop->prepares == 2 && loop->steps == 2 && loop->ends == 1);
	CHECK_LOGIC_ENGINE(loop->idles == 1 && loop->last_idle == 0.0625f && loop->last_step == 0.25f);
	CHECK_LOGIC_ENGINE(loop->events == 1 && loop->last_event != nullptr && loop->last_event == event.ptr());
	CHECK_LOGIC_ENGINE(loop->texts == 1 && loop->last_text == text);
	CHECK_LOGIC_ENGINE(loop->notifications == 1 && loop->last_reversed);
	CHECK_LOGIC_ENGINE(loop->drops == 1 && loop->last_screen == 2 && loop->last_files.size() == 1);
	if (loop->last_files.size() == 1) {
		CHECK_LOGIC_ENGINE(loop->last_files[0] == files[0]);
	}
	CHECK_LOGIC_ENGINE(loop->menus == 1 && loop->last_id == id && loop->last_meta == meta);
	CHECK_LOGIC_ENGINE(loop->finishes == 1);
	memdelete(engine);
	CHECK_LOGIC_ENGINE(destroyed_engines == 1 && destroyed_loops == 0);
	memdelete(loop);
	CHECK_LOGIC_ENGINE(destroyed_loops == 1);

	OS::get_singleton()->print("Logic engine: %s (%d failures)\n", failures ? "FAILED" : "PASS", failures);
	OS::get_singleton()->set_exit_code(failures ? 1 : 0);
#undef CHECK_LOGIC_ENGINE
	return nullptr;
}

} // namespace TestLogicEngine

#endif // DEBUG_ENABLED
